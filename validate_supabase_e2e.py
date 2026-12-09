import json
import os
from datetime import datetime, timezone
from urllib.parse import quote_plus
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

user = os.getenv("SUPABASE_DB_USER", "postgres.vwxuqwyrvpwtwgpryfrp")
password = quote_plus(os.getenv("SUPABASE_DB_PASSWORD", ""))
host = os.getenv("SUPABASE_DB_HOST", "aws-1-ap-southeast-1.pooler.supabase.com")
port = os.getenv("SUPABASE_DB_PORT", "5432")
dbname = os.getenv("SUPABASE_DB_NAME", "postgres")

DATABASE_URL = f"postgresql+psycopg://{user}:{password}@{host}:{port}/{dbname}?sslmode=require"
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

with engine.connect() as conn:
    df_cat = pd.read_sql(text("SELECT id, code, name FROM categories"), conn)
    df_prod = pd.read_sql(text("SELECT * FROM products ORDER BY id"), conn)
    df_top_view = pd.read_sql(
        text("""
            SELECT product_id, SUM(sold_qty)::int AS total_sold
            FROM v_top_products
            GROUP BY product_id
            ORDER BY total_sold DESC
        """),
        conn,
    )
    total_orders = conn.execute(text("SELECT COUNT(*) FROM orders")).scalar()

df = df_prod.merge(df_cat, left_on="category_id", right_on="id", suffixes=("", "_cat"))
df = df.merge(df_top_view, left_on="id", right_on="product_id", how="left")
df["total_sold"] = df["total_sold"].fillna(df["ipos_sold_total"]).astype(int)

# 1. Validasi aturan harga & kelengkapan master
invalid_price = df[df["wholesale_price"] > df["retail_price"]]
inactive_items = df[~df["is_active"]]

# 2. Kalkulasi aturan Low Stock Alert DS (periode primer 61 hari)
df["rata_terjual_per_hari"] = (df["ipos_sold_total"] / 61.0).round(2)
df["estimasi_hari_habis"] = df.apply(
    lambda r: round(r["stock"] / r["rata_terjual_per_hari"], 1)
    if r["rata_terjual_per_hari"] > 0 else 999.0,
    axis=1,
)
df["status_stok"] = df.apply(
    lambda r: "Kritis (Segera Restock)"
    if (r["stock"] <= 20 or r["estimasi_hari_habis"] <= 7)
    else "Aman",
    axis=1,
)
df["estimasi_omset_historis"] = df["ipos_sold_total"] * df["retail_price"]

print("=== HASIL VALIDASI END-TO-END SUPABASE ===")
print(f"Total Produk di DB      : {len(df)} item (Aktif: {df['is_active'].sum()}, Nonaktif: {len(inactive_items)})")
print(f"Total Transaksi Web     : {total_orders} order")
print(f"Pelanggaran Harga       : {len(invalid_price)} item")
print(f"Produk Status Kritis    : {(df['status_stok'] == 'Kritis (Segera Restock)').sum()} item")
print("\nRincian Produk Nonaktif (image_url null):")
print(inactive_items[["id", "code", "name", "code_cat", "stock"]].to_string(index=False))

# 3. Ekspor payload analitik tervalidasi dari Supabase
kritis_df = df[df["status_stok"] == "Kritis (Segera Restock)"].sort_values("estimasi_hari_habis")
kat_df = (
    df.groupby(["code_cat", "name_cat"], as_index=False)
    .agg(jumlah_produk=("id", "count"), total_terjual=("total_sold", "sum"), total_omset=("estimasi_omset_historis", "sum"))
    .sort_values("total_omset", ascending=False)
)

payload = {
    "meta": {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "supabase_production_terabulen",
        "periode_historis_hari": 61,
        "total_produk": int(len(df)),
        "total_produk_aktif": int(df["is_active"].sum()),
        "total_orders_web": int(total_orders),
    },
    "top_produk_terlaris": df.sort_values("total_sold", ascending=False)
    .head(10)[["code", "name", "code_cat", "total_sold", "retail_price", "wholesale_price"]]
    .to_dict(orient="records"),
    "kontribusi_kategori": kat_df.to_dict(orient="records"),
    "low_stock_alerts": kritis_df[
        ["code", "name", "code_cat", "stock", "rata_terjual_per_hari", "estimasi_hari_habis", "status_stok"]
    ].to_dict(orient="records"),
}

with open("dashboard_analytics_live.json", "w", encoding="utf-8") as f:
    json.dump(payload, f, indent=2, ensure_ascii=False)

print("\nFile `dashboard_analytics_live.json` berhasil dibuat!")