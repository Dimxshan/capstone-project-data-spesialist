import os
from urllib.parse import quote_plus
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

st.set_page_config(
    page_title="Dashboard Bisnis — Grosir Tera Bulen",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# === CUSTOM CSS UNTUK KARTU KPI & TIPOGRAFI ===
st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
        }
        div[data-testid="stMetric"] {
            background-color: rgba(255, 255, 255, 0.03);
            border: 1px solid rgba(148, 163, 184, 0.2);
            border-left: 4px solid #38bdf8;
            border-radius: 10px;
            padding: 14px 18px;
        }
        div[data-testid="stMetricLabel"] {
            font-size: 0.85rem;
            opacity: 0.85;
        }
        div[data-testid="stMetricValue"] {
            font-size: 1.75rem;
            font-weight: 700;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
        }
        .stTabs [data-baseweb="tab"] {
            padding: 8px 18px;
            border-radius: 8px 8px 0 0;
            font-weight: 600;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_secret_or_env(key: str, default: str = "") -> str:
    val = os.getenv(key)
    if val:
        return val
    try:
        return str(st.secrets.get(key, default))
    except Exception:
        return default


def get_supabase_engine():
    user = get_secret_or_env("SUPABASE_DB_USER", "postgres.vwxuqwyrvpwtwgpryfrp")
    raw_pass = get_secret_or_env("SUPABASE_DB_PASSWORD", "")
    host = get_secret_or_env("SUPABASE_DB_HOST", "aws-1-ap-southeast-1.pooler.supabase.com")
    port = get_secret_or_env("SUPABASE_DB_PORT", "5432")
    dbname = get_secret_or_env("SUPABASE_DB_NAME", "postgres")
    if not raw_pass:
        return None
    password = quote_plus(raw_pass)
    uri = f"postgresql+psycopg://{user}:{password}@{host}:{port}/{dbname}?sslmode=require"
    return create_engine(uri, pool_pre_ping=True)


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
        df["is_active"] = True
    if "total_sold" not in df.columns:
        df["total_sold"] = df["ipos_sold_total"]
    return df


def enrich_business_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Aturan bisnis Grosir Tera Bulen (periode primer IPOS 4.0 = 61 hari)."""
    df = normalize_columns(df.copy())
    df["rata_terjual_per_hari"] = (df["ipos_sold_total"] / 61.0).round(2)
    df["estimasi_hari_habis"] = df.apply(
        lambda r: round(r["stock"] / r["rata_terjual_per_hari"], 1)
        if r["rata_terjual_per_hari"] > 0
        else 999.0,
        axis=1,
    )
    df["status_stok"] = df.apply(
        lambda r: "Kritis (Segera Restock)"
        if (r["stock"] <= 20 or r["estimasi_hari_habis"] <= 7)
        else "Aman",
        axis=1,
    )
    df["estimasi_omset_eceran"] = df["total_sold"] * df["retail_price"]
    df["estimasi_omset_warung"] = df["total_sold"] * df["wholesale_price"]
    df["selisih_harga_warung"] = df["retail_price"] - df["wholesale_price"]
    df["diskon_warung_persen"] = (
        (df["selisih_harga_warung"] / df["retail_price"].replace(0, pd.NA)) * 100
    ).fillna(0).round(1)
    return df


def format_rupiah(angka: float) -> str:
    return f"Rp {int(round(angka)):,}".replace(",", ".")


@st.cache_data(ttl=60)
def load_from_supabase():
    engine = get_supabase_engine()
    if engine is None:
        raise ValueError("SUPABASE_DB_PASSWORD belum diisi di file .env.")
    with engine.connect() as conn:
        df_cat = pd.read_sql(text("SELECT id, code, name FROM categories"), conn)
        df_prod = pd.read_sql(text("SELECT * FROM products ORDER BY id"), conn)
        df_top = pd.read_sql(
            text("""
                SELECT product_id, SUM(sold_qty)::int AS total_sold
                FROM v_top_products
                GROUP BY product_id
            """),
            conn,
        )
        total_orders = conn.execute(text("SELECT COUNT(*) FROM orders")).scalar()

    df = df_prod.merge(df_cat, left_on="category_id", right_on="id", suffixes=("", "_cat"))
    df = df.merge(df_top, left_on="id", right_on="product_id", how="left")
    df["total_sold"] = df["total_sold"].fillna(df["ipos_sold_total"]).astype(int)
    return enrich_business_metrics(df), int(total_orders)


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

if sumber_data == "Live Database (Supabase)":
    try:
        df_raw, total_orders_web = load_from_supabase()
        st.sidebar.success("Terhubung ke Supabase (`terabulen`)")
        if st.sidebar.button("🔄 Refresh Data Live", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
    except Exception as e:
        st.sidebar.error(f"Gagal konek Supabase: {e}")
        if os.path.exists("katalog_produk_terabulen.csv"):
            st.sidebar.info("Fallback ke `katalog_produk_terabulen.csv` lokal.")
            df_raw = enrich_business_metrics(pd.read_csv("katalog_produk_terabulen.csv"))
else:
    uploaded = st.sidebar.file_uploader(
        "Unggah file katalog (.csv / .json)",
        type=["csv", "json"],
    )
    if uploaded is not None:
        if uploaded.name.endswith(".csv"):
            df_raw = enrich_business_metrics(pd.read_csv(uploaded))
        else:
            df_raw = enrich_business_metrics(pd.read_json(uploaded))
        st.sidebar.success(f"Memuat: {uploaded.name}")
    elif os.path.exists("katalog_produk_terabulen.csv"):
        df_raw = enrich_business_metrics(pd.read_csv("katalog_produk_terabulen.csv"))
        st.sidebar.info("Default: `katalog_produk_terabulen.csv` lokal.")

if df_raw is None or df_raw.empty:
    st.warning("Data belum tersedia. Pastikan `.env` terisi atau unggah file CSV/JSON.")
    st.stop()

st.sidebar.subheader("🔍 Filter Data")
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
    ["Semua", "Aktif di Web", "Nonaktif (Foto Kosong)"],
)

df_filtered = df_raw[df_raw["name_cat"].isin(pilih_kategori)].copy()
if pilih_stok != "Semua":
    df_filtered = df_filtered[df_filtered["status_stok"] == pilih_stok]
if pilih_aktif == "Aktif di Web":
    df_filtered = df_filtered[df_filtered["is_active"] == True]
elif pilih_aktif == "Nonaktif (Foto Kosong)":
    df_filtered = df_filtered[df_filtered["is_active"] == False]

# === HEADER UTAMA ===
st.title("📊 Dashboard Pemantau Bisnis — Grosir Tera Bulen")
st.caption(
    "Analitik Penjualan Primer IPOS 4.0 (01/10/2026 – 30/11/2026 • 61 Hari) & Sinkronisasi Live Supabase"
)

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
        st.plotly_chart(fig_top, use_container_width=True)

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
        st.plotly_chart(fig_kat, use_container_width=True)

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
    st.plotly_chart(fig_seg, use_container_width=True)

# --- TAB 2: PERINGATAN RESTOCK ---
with tab_restock:
    kritis_df = df_filtered[
        df_filtered["status_stok"] == "Kritis (Segera Restock)"
    ].sort_values("estimasi_hari_habis")

    if kritis_df.empty:
        st.success("Semua produk pada filter saat ini memiliki stok dalam batas aman.")
    else:
        st.error(
            f"Terdapat **{len(kritis_df)} produk** yang perlu segera di-restock (stok tersisa <= 20 unit atau estimasi habis <= 7 hari)."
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
                use_container_width=True,
                hide_index=True,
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
                x=7, line_dash="dash", line_color="#f87171", annotation_text="Batas 7 Hari"
            )
            fig_kritis.update_traces(texttemplate="%{text:.1f} hr", textposition="outside")
            fig_kritis.update_layout(
                height=320,
                coloraxis_showscale=False,
                margin=dict(l=10, r=40, t=10, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_kritis, use_container_width=True)

# --- TAB 3: SEGMENTASI HARGA & KATALOG ---
with tab_katalog:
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
        use_container_width=True,
        hide_index=True,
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
    col_head, col_dl = st.columns([3, 1])
    with col_head:
        st.subheader("Daftar Lengkap Katalog Produk")
    with col_dl:
        csv_export = df_filtered.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="⬇️ Unduh CSV Terfilter",
            data=csv_export,
            file_name="laporan_analitik_terabulen.csv",
            mime="text/csv",
            use_container_width=True,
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
        use_container_width=True,
        hide_index=True,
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