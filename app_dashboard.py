import os
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
FALLBACK_CSV_PATH = BASE_DIR / "katalog_produk_terabulen.csv"

# Konstanta aturan bisnis Grosir Tera Bulen (JANGAN UBAH)
PERIODE_HISTORIS_HARI = 61.0
AMBANG_STOK_KRITIS = 20
AMBANG_HARI_HABIS_KRITIS = 7
KETENGAN_ITEM_CODES = {"JJN001", "JJN003", "RKKECER01"}
KETENGAN_ITEM_NAMES = {"ECER 1000", "ECER 2000", "ROKO ECER FILTER"}

st.set_page_config(
    page_title="Dashboard Bisnis — Grosir Tera Bulen",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="auto",
)


def is_embed_mode() -> bool:
    """Deteksi mode embed (?embed=true) melalui st.query_params."""
    embed_val = str(st.query_params.get("embed", "")).strip().lower()
    return embed_val in {"true", "1", "yes"}


EMBED_MODE = is_embed_mode()

# === CUSTOM CSS UNTUK KARTU KPI, TIPOGRAFI, RESPONSIVITAS & MODE EMBED ===
container_padding = (
    "padding-top: 0.75rem; padding-bottom: 1rem; padding-left: 1.25rem; padding-right: 1.25rem;"
    if EMBED_MODE
    else "padding-top: 1.5rem; padding-bottom: 2rem;"
)
embed_chrome_css = (
    """
        header[data-testid="stHeader"] {
            background: transparent;
            height: 2.25rem;
        }
        footer {
            display: none;
        }
    """
    if EMBED_MODE
    else ""
)

st.html(
    f"""
    <style>
        .block-container {{
            {container_padding}
        }}
        {embed_chrome_css}
        div[data-testid="stMetric"] {{
            background-color: rgba(255, 255, 255, 0.03);
            border: 1px solid rgba(148, 163, 184, 0.2);
            border-left: 4px solid #38bdf8;
            border-radius: 10px;
            padding: 14px 18px;
        }}
        div[data-testid="stMetricLabel"] {{
            font-size: 0.85rem;
            opacity: 0.85;
        }}
        div[data-testid="stMetricValue"] {{
            font-size: 1.75rem;
            font-weight: 700;
        }}
        .stTabs [data-baseweb="tab-list"] {{
            gap: 8px;
            flex-wrap: wrap;
        }}
        .stTabs [data-baseweb="tab"] {{
            padding: 8px 18px;
            border-radius: 8px 8px 0 0;
            font-weight: 600;
        }}
        @media (max-width: 768px) {{
            .block-container {{
                padding-top: 0.5rem;
                padding-bottom: 1rem;
                padding-left: 0.75rem;
                padding-right: 0.75rem;
            }}
            div[data-testid="stMetric"] {{
                padding: 10px 12px;
            }}
            div[data-testid="stMetricValue"] {{
                font-size: 1.35rem;
            }}
        }}
    </style>
    """
)


def get_config(key: str, default: str = "") -> str:
    """Ambil konfigurasi dari os.getenv terlebih dahulu, lalu fallback ke st.secrets."""
    env_val = os.getenv(key)
    if env_val is not None and env_val.strip() != "":
        return env_val.strip()
    try:
        if key in st.secrets:
            secret_val = st.secrets[key]
            if secret_val is not None and str(secret_val).strip() != "":
                return str(secret_val).strip()
    except Exception:
        pass
    return default


def get_supabase_engine():
    """Buat SQLAlchemy engine ke Supabase Session Pooler menggunakan driver psycopg."""
    user = get_config("SUPABASE_DB_USER")
    raw_pass = get_config("SUPABASE_DB_PASSWORD")
    host = get_config("SUPABASE_DB_HOST")
    port = get_config("SUPABASE_DB_PORT", "5432")
    dbname = get_config("SUPABASE_DB_NAME", "postgres")

    if not user or not raw_pass or not host:
        return None
    if raw_pass.startswith("<") or user.startswith("<") or host.startswith("<"):
        return None

    password = quote_plus(raw_pass)
    uri = f"postgresql+psycopg://{user}:{password}@{host}:{port}/{dbname}?sslmode=require"
    return create_engine(
        uri,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10},
    )


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    rename_map = {
        "kode_item": "code",
        "nama_item": "name",
        "kode_jenis": "code_cat",
        "kategori": "name_cat",
        "satuan": "unit",
        "harga_eceran": "retail_price",
        "harga_warung": "wholesale_price",
        "stok_tersedia": "stock",
        "total_terjual_historis": "ipos_sold_total",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})
    if "code_cat" not in df.columns:
        df["code_cat"] = "-"
    if "name_cat" not in df.columns:
        df["name_cat"] = df["code_cat"]
    if "is_active" not in df.columns:
        # Pertahankan pemisahan 3 item kasir ketengan pada mode fallback CSV/JSON
        is_ketengan = df["code"].astype(str).str.upper().isin(KETENGAN_ITEM_CODES) | (
            df["name"].astype(str).str.upper().isin(KETENGAN_ITEM_NAMES)
        )
        df["is_active"] = ~is_ketengan
    else:
        df["is_active"] = df["is_active"].astype(bool)
    if "total_sold" not in df.columns:
        df["total_sold"] = df["ipos_sold_total"]
    return df


def enrich_business_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Aturan bisnis Grosir Tera Bulen (periode primer IPOS 4.0 = 61 hari)."""
    df = normalize_columns(df.copy())
    df["rata_terjual_per_hari"] = (df["ipos_sold_total"] / PERIODE_HISTORIS_HARI).round(2)
    df["estimasi_hari_habis"] = df.apply(
        lambda r: round(r["stock"] / r["rata_terjual_per_hari"], 1)
        if r["rata_terjual_per_hari"] > 0
        else 999.0,
        axis=1,
    )
    df["status_stok"] = df.apply(
        lambda r: "Kritis (Segera Restock)"
        if (r["stock"] <= AMBANG_STOK_KRITIS or r["estimasi_hari_habis"] <= AMBANG_HARI_HABIS_KRITIS)
        else "Aman",
        axis=1,
    )
    df["harga_valid"] = df["wholesale_price"] <= df["retail_price"]
    df["estimasi_omset_eceran"] = df["total_sold"] * df["retail_price"]
    df["estimasi_omset_warung"] = df["total_sold"] * df["wholesale_price"]
    df["selisih_harga_warung"] = df["retail_price"] - df["wholesale_price"]
    df["diskon_warung_persen"] = (
        (df["selisih_harga_warung"] / df["retail_price"].replace(0, pd.NA)) * 100
    ).fillna(0).round(1)
    return df


def format_rupiah(angka: float) -> str:
    return f"Rp {int(round(angka)):,}".replace(",", ".")


@st.cache_data(ttl=300, show_spinner="Memuat data live dari Supabase...")
def load_from_supabase() -> tuple[pd.DataFrame, int]:
    engine = get_supabase_engine()
    if engine is None:
        raise RuntimeError("Kredensial Supabase belum lengkap atau masih menggunakan placeholder.")
    try:
        with engine.connect() as conn:
            df_cat = pd.read_sql(text("SELECT id, code, name FROM categories"), conn)
            df_prod = pd.read_sql(text("SELECT * FROM products ORDER BY id"), conn)
            df_top = pd.read_sql(
                text(
                    """
                    SELECT product_id, SUM(sold_qty)::int AS total_sold
                    FROM v_top_products
                    GROUP BY product_id
                    """
                ),
                conn,
            )
            total_orders = conn.execute(text("SELECT COUNT(*) FROM orders")).scalar() or 0
    finally:
        engine.dispose()

    df = df_prod.merge(df_cat, left_on="category_id", right_on="id", suffixes=("", "_cat"))
    df = df.merge(df_top, left_on="id", right_on="product_id", how="left")
    df["total_sold"] = df["total_sold"].fillna(df["ipos_sold_total"]).astype(int)
    return enrich_business_metrics(df), int(total_orders)


@st.cache_data(ttl=300, show_spinner=False)
def load_local_csv(csv_path: str) -> pd.DataFrame:
    return enrich_business_metrics(pd.read_csv(csv_path))


# === SIDEBAR: SUMBER DATA & FILTER ===
st.sidebar.title("🏪 Grosir Tera Bulen")
st.sidebar.caption("Tim Capstone A26-CS075 • Data Science")
st.sidebar.divider()

sumber_data = st.sidebar.radio(
    "Sumber Data",
    ["Live Database (Supabase)", "Unggah File (CSV / JSON)"],
)

total_orders_web = 0
df_raw = None
fallback_warning = None

if sumber_data == "Live Database (Supabase)":
    try:
        df_raw, total_orders_web = load_from_supabase()
        st.sidebar.success("Terhubung ke Supabase (`terabulen`)")
        st.sidebar.caption("Cache query aktif selama 5 menit.")
    except Exception:
        st.sidebar.warning("Mode fallback: data CSV lokal")
        if FALLBACK_CSV_PATH.exists():
            df_raw = load_local_csv(str(FALLBACK_CSV_PATH))
            fallback_warning = (
                "Koneksi ke database live Supabase sedang tidak tersedia, timeout, atau "
                "kredensial belum dikonfigurasi. Dasbor otomatis menampilkan data lokal "
                "`katalog_produk_terabulen.csv` agar tetap dapat digunakan."
            )
        else:
            fallback_warning = (
                "Koneksi ke database live Supabase gagal dan file cadangan "
                "`katalog_produk_terabulen.csv` tidak ditemukan."
            )

    if st.sidebar.button(
        "Refresh Data Live",
        icon=":material/refresh:",
        width="stretch",
    ):
        st.cache_data.clear()
        st.rerun()
else:
    uploaded = st.sidebar.file_uploader(
        "Unggah file katalog (.csv / .json)",
        type=["csv", "json"],
    )
    if uploaded is not None:
        try:
            if uploaded.name.lower().endswith(".csv"):
                df_raw = enrich_business_metrics(pd.read_csv(uploaded))
            else:
                df_raw = enrich_business_metrics(pd.read_json(uploaded))
            st.sidebar.success(f"Memuat: {uploaded.name}")
        except Exception:
            st.warning(
                "Format file yang diunggah tidak sesuai skema katalog. "
                "Pastikan kolom sesuai `kamus_data.md`.",
                title="Gagal membaca file",
            )
            st.stop()
    elif FALLBACK_CSV_PATH.exists():
        df_raw = load_local_csv(str(FALLBACK_CSV_PATH))
        st.sidebar.info("Default: `katalog_produk_terabulen.csv` lokal.")

if df_raw is None or df_raw.empty:
    st.warning(
        "Data belum tersedia. Pastikan kredensial Supabase sudah dikonfigurasi "
        "di Secrets / `.env` atau unggah file CSV/JSON katalog.",
        title="Data tidak tersedia",
    )
    st.stop()

st.sidebar.subheader("Filter Data")
semua_kategori = sorted(df_raw["name_cat"].dropna().unique().tolist())
pilih_kategori = st.sidebar.multiselect(
    "Kategori Produk",
    options=semua_kategori,
    default=semua_kategori,
)
pilih_stok = st.sidebar.selectbox(
    "Status Stok",
    ["Semua", "Kritis (Segera Restock)", "Aman"],
)
pilih_aktif = st.sidebar.selectbox(
    "Status Etalase Web",
    ["Semua", "Aktif di Web", "Nonaktif (Ketengan / Foto Kosong)"],
)

df_filtered = df_raw[df_raw["name_cat"].isin(pilih_kategori)].copy()
if pilih_stok != "Semua":
    df_filtered = df_filtered[df_filtered["status_stok"] == pilih_stok]
if pilih_aktif == "Aktif di Web":
    df_filtered = df_filtered[df_filtered["is_active"]]
elif pilih_aktif == "Nonaktif (Ketengan / Foto Kosong)":
    df_filtered = df_filtered[~df_filtered["is_active"]]

# === HEADER UTAMA ===
if EMBED_MODE:
    st.subheader("📊 Dashboard Pemantau Bisnis — Grosir Tera Bulen")
else:
    st.title("📊 Dashboard Pemantau Bisnis — Grosir Tera Bulen")

st.caption(
    "Analitik Penjualan Primer IPOS 4.0 (01/10/2026 – 30/11/2026 • 61 Hari) & Sinkronisasi Live Supabase"
)

if fallback_warning:
    st.warning(fallback_warning, title="Mode Fallback Aktif")

if df_filtered.empty:
    st.info("Tidak ada data yang cocok dengan kombinasi filter saat ini.")
    st.stop()

# === KARTU KPI ===
c1, c2, c3, c4 = st.columns(4)
c1.metric(
    "Total Produk Terfilter",
    f"{len(df_filtered)} Item",
    f"Aktif: {int(df_filtered['is_active'].sum())} | Nonaktif: {int((~df_filtered['is_active']).sum())}",
)
c2.metric(
    "Total Unit Terjual",
    f"{int(df_filtered['total_sold'].sum()):,}".replace(",", ".") + " Unit",
    f"Order Web Masuk: {total_orders_web}",
)
c3.metric(
    "Estimasi Omset (Eceran)",
    format_rupiah(df_filtered["estimasi_omset_eceran"].sum()),
    f"Grosir Warung: {format_rupiah(df_filtered['estimasi_omset_warung'].sum())}",
)
jumlah_kritis = int((df_filtered["status_stok"] == "Kritis (Segera Restock)").sum())
c4.metric(
    "Peringatan Stok Kritis",
    f"{jumlah_kritis} Produk",
    "Stok <= 20 atau Habis <= 7 hari",
    delta_color="inverse",
)

st.write("")

# === NAVIGASI TAB ===
tab_ringkasan, tab_restock, tab_katalog = st.tabs(
    ["📈 Ringkasan & Visualisasi", "🚨 Peringatan Restock", "📋 Segmentasi Harga & Katalog"]
)

# --- TAB 1: RINGKASAN & VISUALISASI ---
with tab_ringkasan:
    col_l, col_r = st.columns([1.25, 1])

    with col_l:
        st.subheader("🏆 Top 10 Produk Terlaris (Unit)")
        top10 = (
            df_filtered.sort_values("total_sold", ascending=False)
            .head(10)
            .sort_values("total_sold", ascending=True)
        )
        fig_top = px.bar(
            top10,
            x="total_sold",
            y="name",
            orientation="h",
            text="total_sold",
            color="total_sold",
            color_continuous_scale="Tealgrn",
            labels={"total_sold": "Total Terjual (Unit)", "name": ""},
            hover_data={"name_cat": True, "stock": True, "retail_price": ":,"},
        )
        fig_top.update_traces(textposition="outside", cliponaxis=False)
        fig_top.update_layout(
            height=420,
            coloraxis_showscale=False,
            margin=dict(l=10, r=40, t=10, b=10),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(showgrid=True, gridcolor="rgba(148,163,184,0.15)"),
        )
        st.plotly_chart(
            fig_top,
            width="stretch",
            alt="Peringkat 10 produk dengan volume penjualan tertinggi dalam satuan unit",
        )

    with col_r:
        st.subheader("📦 Proporsi Omset per Kategori")
        kat_df = (
            df_filtered.groupby("name_cat", as_index=False)["estimasi_omset_eceran"]
            .sum()
            .sort_values("estimasi_omset_eceran", ascending=False)
        )
        fig_kat = px.pie(
            kat_df,
            names="name_cat",
            values="estimasi_omset_eceran",
            hole=0.52,
            color_discrete_sequence=px.colors.qualitative.Pastel,
        )
        fig_kat.update_traces(
            textposition="inside",
            textinfo="percent",
            hovertemplate="<b>%{label}</b><br>Omset: Rp %{value:,.0f}<br>Kontribusi: %{percent}<extra></extra>",
        )
        fig_kat.update_layout(
            height=420,
            margin=dict(l=10, r=10, t=10, b=40),
            paper_bgcolor="rgba(0,0,0,0)",
            legend=dict(orientation="h", yanchor="top", y=-0.05, xanchor="center", x=0.5),
        )
        st.plotly_chart(
            fig_kat,
            width="stretch",
            alt="Proporsi estimasi omset eceran berdasarkan kategori produk",
        )

    st.subheader("🏪 Perbandingan Rata-rata Harga Eceran vs Grosir Warung")
    seg_chart_df = (
        df_filtered.groupby("name_cat", as_index=False)
        .agg(Eceran=("retail_price", "mean"), Warung=("wholesale_price", "mean"))
        .melt(id_vars="name_cat", var_name="Segmen", value_name="Rata_Harga")
    )
    fig_seg = px.bar(
        seg_chart_df,
        x="name_cat",
        y="Rata_Harga",
        color="Segmen",
        barmode="group",
        color_discrete_map={"Eceran": "#38bdf8", "Warung": "#34d399"},
        labels={"name_cat": "Kategori", "Rata_Harga": "Rata-rata Harga (Rp)"},
    )
    fig_seg.update_layout(
        height=340,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(showgrid=True, gridcolor="rgba(148,163,184,0.15)"),
    )
    st.plotly_chart(
        fig_seg,
        width="stretch",
        alt="Perbandingan rata-rata harga eceran dan grosir warung pada setiap kategori produk",
    )

# --- TAB 2: PERINGATAN RESTOCK ---
with tab_restock:
    kritis_df = df_filtered[
        df_filtered["status_stok"] == "Kritis (Segera Restock)"
    ].sort_values("estimasi_hari_habis")

    if kritis_df.empty:
        st.success("Semua produk pada filter saat ini memiliki stok dalam batas aman.")
    else:
        st.error(
            f"Terdapat **{len(kritis_df)} produk** yang perlu segera di-restock "
            f"(stok tersisa <= {AMBANG_STOK_KRITIS} unit atau estimasi habis <= {AMBANG_HARI_HABIS_KRITIS} hari)."
        )

        col_k1, col_k2 = st.columns([1.4, 1])
        with col_k1:
            st.dataframe(
                kritis_df[
                    [
                        "code",
                        "name",
                        "name_cat",
                        "stock",
                        "rata_terjual_per_hari",
                        "estimasi_hari_habis",
                        "is_active",
                    ]
                ],
                width="stretch",
                hide_index=True,
                alt="Daftar produk berstatus stok kritis beserta laju penjualan harian dan estimasi hari habis",
                column_config={
                    "code": st.column_config.TextColumn("Kode"),
                    "name": st.column_config.TextColumn("Nama Produk"),
                    "name_cat": st.column_config.TextColumn("Kategori"),
                    "stock": st.column_config.ProgressColumn(
                        "Sisa Stok",
                        min_value=0,
                        max_value=int(max(df_raw["stock"].max(), 30)),
                        format="%d unit",
                    ),
                    "rata_terjual_per_hari": st.column_config.NumberColumn(
                        "Laju/Hari", format="%.2f"
                    ),
                    "estimasi_hari_habis": st.column_config.NumberColumn(
                        "Est. Habis", format="%.1f hari"
                    ),
                    "is_active": st.column_config.CheckboxColumn("Aktif Web"),
                },
            )

        with col_k2:
            plot_kritis = kritis_df.sort_values("estimasi_hari_habis", ascending=False)
            fig_kritis = px.bar(
                plot_kritis,
                x="estimasi_hari_habis",
                y="name",
                orientation="h",
                text="estimasi_hari_habis",
                color="estimasi_hari_habis",
                color_continuous_scale="OrRd_r",
                labels={"estimasi_hari_habis": "Estimasi Habis (Hari)", "name": ""},
            )
            fig_kritis.add_vline(
                x=AMBANG_HARI_HABIS_KRITIS,
                line_dash="dash",
                line_color="#f87171",
                annotation_text="Batas 7 Hari",
            )
            fig_kritis.update_traces(texttemplate="%{text:.1f} hr", textposition="outside")
            fig_kritis.update_layout(
                height=320,
                coloraxis_showscale=False,
                margin=dict(l=10, r=40, t=10, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(
                fig_kritis,
                width="stretch",
                alt="Estimasi sisa hari sebelum stok habis untuk produk kritis dibandingkan ambang batas 7 hari",
            )

# --- TAB 3: SEGMENTASI HARGA & KATALOG ---
with tab_katalog:
    pelanggaran_harga = int((~df_filtered["harga_valid"]).sum())
    if pelanggaran_harga > 0:
        st.warning(
            f"Terdeteksi **{pelanggaran_harga} produk** melanggar aturan harga "
            "`harga_warung <= harga_eceran`. Harap periksa kembali data katalog.",
            title="Peringatan Validasi Harga",
        )

    st.subheader("Ringkasan Margin Diskon Segmen Warung per Kategori")
    seg_table = (
        df_filtered.groupby("name_cat", as_index=False)
        .agg(
            jumlah_item=("code", "count"),
            rata_harga_eceran=("retail_price", "mean"),
            rata_harga_warung=("wholesale_price", "mean"),
            rata_diskon_warung_persen=("diskon_warung_persen", "mean"),
        )
        .round(1)
    )
    st.dataframe(
        seg_table,
        width="stretch",
        hide_index=True,
        alt="Ringkasan jumlah SKU, rata-rata harga eceran, harga warung, dan diskon warung per kategori",
        column_config={
            "name_cat": st.column_config.TextColumn("Kategori"),
            "jumlah_item": st.column_config.NumberColumn("Jumlah SKU", format="%d item"),
            "rata_harga_eceran": st.column_config.NumberColumn("Rata-rata Eceran", format="Rp %d"),
            "rata_harga_warung": st.column_config.NumberColumn("Rata-rata Warung", format="Rp %d"),
            "rata_diskon_warung_persen": st.column_config.NumberColumn(
                "Rata-rata Diskon Warung", format="%.1f%%"
            ),
        },
    )

    st.divider()
    col_head, col_dl = st.columns([3, 1], vertical_alignment="bottom")
    with col_head:
        st.subheader("Daftar Lengkap Katalog Produk")
    with col_dl:
        csv_export = df_filtered.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Unduh CSV Terfilter",
            icon=":material/download:",
            data=csv_export,
            file_name="laporan_analitik_terabulen.csv",
            mime="text/csv",
            width="stretch",
        )

    st.dataframe(
        df_filtered[
            [
                "code",
                "name",
                "name_cat",
                "unit",
                "retail_price",
                "wholesale_price",
                "stock",
                "total_sold",
                "estimasi_hari_habis",
                "status_stok",
                "is_active",
            ]
        ],
        width="stretch",
        hide_index=True,
        alt="Tabel lengkap katalog produk terfilter berisi harga eceran, harga warung, stok, penjualan, dan status etalase",
        column_config={
            "code": st.column_config.TextColumn("Kode"),
            "name": st.column_config.TextColumn("Nama Produk"),
            "name_cat": st.column_config.TextColumn("Kategori"),
            "unit": st.column_config.TextColumn("Satuan"),
            "retail_price": st.column_config.NumberColumn("Harga Eceran", format="Rp %d"),
            "wholesale_price": st.column_config.NumberColumn("Harga Warung", format="Rp %d"),
            "stock": st.column_config.NumberColumn("Stok", format="%d"),
            "total_sold": st.column_config.NumberColumn("Terjual", format="%d"),
            "estimasi_hari_habis": st.column_config.NumberColumn("Est. Habis", format="%.1f hr"),
            "status_stok": st.column_config.TextColumn("Status Stok"),
            "is_active": st.column_config.CheckboxColumn("Aktif Web"),
        },
    )
