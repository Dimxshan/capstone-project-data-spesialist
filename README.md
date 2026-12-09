# terabulen-data-science

![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![Supabase](https://img.shields.io/badge/supabase-postgres-3ECF8E?logo=supabase&logoColor=white)

Data pipeline, validator, dan dasbor analitik untuk **Grosir Tera Bulen** (UMKM, Cibiru, Bandung) — divisi Data Science, Capstone **A26-CS075**, Program Asah 2026 (Dicoding & GoTo).

**Yang disediakan repo ini:**

- ETL + EDA laporan kasir IPOS 4.0 → dataset bersih
- Validator end-to-end untuk database produksi Supabase → JSON analitik untuk Full-Stack
- Dasbor Streamlit + Plotly (mode live DB atau upload `.csv` / `.json`)
- Dataset sintetis klasifikasi *intent* (4 kelas) untuk Gen AI

---

## Arsitektur

```mermaid
flowchart LR
    IPOS[(IPOS 4.0 report)] --> NB1[01_data_wrangling_dan_eda.ipynb]
    NB1 --> TRX[transaksi_harian_ipos.csv]
    NB1 --> CAT[katalog_produk_terabulen.csv/json]

    DB[(Supabase<br/>terabulen)] --> VAL[validate_supabase_e2e.py]
    VAL --> JSON[dashboard_analytics_live.json]
    DB --> APP[app_dashboard.py<br/>Streamlit + Plotly]
    UP[/upload .csv / .json/] --> APP

    NB2[02_generate_intent_dataset.ipynb] --> INT[intent_train.csv<br/>intent_test.csv]

    JSON --> FS{{Full-Stack}}
    CAT --> FS
    CAT --> GEN{{Gen AI / RAG}}
    INT --> GEN
```

## Tech Stack

| Layer | Tools |
|-------|-------|
| Language | Python 3.10+ (diuji di 3.13 / Windows) |
| Data & EDA | Jupyter Notebook |
| Dashboard | Streamlit, Plotly |
| Database | Supabase (PostgreSQL) via SQLAlchemy + `psycopg[binary]` |

## Struktur Repo

```text
.
├── 01_data_wrangling_dan_eda.ipynb   # cleaning IPOS 4.0 + EDA
├── 02_generate_intent_dataset.ipynb  # generate & split dataset intent
├── app_dashboard.py                  # Streamlit app
├── validate_supabase_e2e.py          # validasi DB + generate JSON payload
├── dashboard_analytics_live.json     # output validator (kontrak untuk FS)
├── katalog_produk_terabulen.{csv,json}   # master 32 produk
├── dataset_intent_chatbot.csv        # 240 baris (train + test)
├── intent_train.csv                  # 192 baris
├── intent_test.csv                   # 48 baris
├── transaksi_harian_ipos.csv         # transaksi harian hasil olahan
├── data.sql                          # referensi skema PostgreSQL
├── kamus_data.md                     # data dictionary
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## Quick Start

```bash
git clone <URL_REPOSITORI>
cd capstone-project

python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS / Linux

pip install -r requirements.txt
cp .env.example .env              # lalu isi kredensial (lihat di bawah)

python validate_supabase_e2e.py   # validasi DB + update dashboard_analytics_live.json
streamlit run app_dashboard.py    # http://localhost:8501
```

### Konfigurasi

Semua konfigurasi lewat `.env` (sudah di-`.gitignore`, **jangan di-commit**).

| Variable | Contoh | Keterangan |
|----------|--------|------------|
| `SUPABASE_DB_USER` | `postgres.<PROJECT_REF>` | User Session Pooler |
| `SUPABASE_DB_PASSWORD` | `<DATABASE_PASSWORD>` | Di-encode otomatis via `urllib.parse.quote_plus()` |
| `SUPABASE_DB_HOST` | `<REGION>.pooler.supabase.com` | Host pooler |
| `SUPABASE_DB_PORT` | `5432` | **Session Pooler** (bukan `6543`) |
| `SUPABASE_DB_NAME` | `postgres` | |

Connection URI yang dipakai: `postgresql+psycopg://<user>:<password>@<host>:<port>/<db>`

### Perintah

| Perintah | Fungsi |
|----------|--------|
| `python validate_supabase_e2e.py` | Cek `products`, `categories`, `orders`, view `v_top_products`; regenerate `dashboard_analytics_live.json` |
| `streamlit run app_dashboard.py` | Jalankan dasbor. Mode di sidebar: **Live Database (Supabase)** / **Unggah File (CSV / JSON)** |

Demo online: *TBD (Streamlit Community Cloud)*

---

## Data

### Primary: IPOS 4.0

| | |
|---|---|
| Periode | 2026-10-01 s/d 2026-11-30 (61 hari) |
| Granularitas | Agregat penjualan per SKU |
| Cakupan | 32 produk, 5 kategori |
| PII | Tidak ada. Digunakan atas izin pemilik UMKM |

| `code_cat` | Kategori |
|------------|----------|
| `CAM` | Sembako & Kebutuhan Pokok |
| `DET` | Sabun & Kebutuhan Rumah Tangga |
| `MKN` | Makanan & Mie Instan |
| `MNM` | Minuman & Kopi Sachet |
| `RKK` | Rokok |

> **Catatan:** SKU (`MINUM54`, `SEMB027`, `AMG001`, ...) dipertahankan sesuai kode kasir IPOS 4.0, jadi prefix-nya **tidak** selaras dengan `code_cat`. Gunakan kolom `code_cat` untuk join/kategori, bukan prefix SKU.

Skema kolom lengkap: [`kamus_data.md`](./kamus_data.md).

### Synthetic: Intent Dataset

Belum ada log chatbot historis, jadi dataset dibangkitkan dari templat di `02_generate_intent_dataset.ipynb` (acuan: 32 produk asli, satuan `PCS`/`BKS`/`RCG`, harga warung vs eceran).

| Intent | Cakupan | Train | Test |
|--------|---------|------:|-----:|
| `produk` | stok, harga, ketersediaan | 48 | 12 |
| `pemesanan` | order + jumlah | 48 | 12 |
| `keluhan` | komplain barang / kirim / transaksi | 48 | 12 |
| `lainnya` | sapaan, jam buka, lokasi, umum | 48 | 12 |
| **Total** | | **192** | **48** |

Split: stratified 80:20, 0 exact duplicate antara train dan test.

**Known limitations:**

- **Near-duplicate:** berbasis templat → struktur kalimat train/test tetap mirip walau tidak identik.
- **Test set kecil** (12/kelas): metrik berpotensi terlalu optimis. Training & evaluasi (F1/accuracy) ada di dokumentasi divisi Gen AI.
- **Coverage bahasa:** slang, typo ekstrem, dan bahasa daerah belum tercakup. Re-evaluasi saat ada data percakapan riil.

---

## Business Logic

### Price constraint

```text
wholesale_price <= retail_price
```

### Low stock alert

Asumsi: laju permintaan konstan (rata-rata 61 hari).

```text
rata_terjual_per_hari = ipos_sold_total / 61.0
estimasi_hari_habis   = stock / rata_terjual_per_hari      # 999.0 jika ipos_sold_total == 0

status = "Kritis (Segera Restock)"  if  stock <= 20  or  estimasi_hari_habis <= 7
```

- Dievaluasi untuk **semua 32 produk**, termasuk yang nonaktif di etalase (mis. `DET001`).
- Ambang `stock <= 20` seragam untuk semua satuan (`PCS`, `BKS`, `RCG`) → tidak dinormalisasi per satuan.

### Validation snapshot (2026-12-05)

| Check | Hasil |
|-------|-------|
| Pelanggaran `wholesale_price <= retail_price` | 0 |
| Total produk | 32 (25 aktif, 7 nonaktif karena `image_url` kosong) |
| Total terjual (61 hari) | 5.111 unit (campuran `PCS`/`BKS`/`RCG`) |
| Estimasi omset | Rp 25.356.500 (eceran) / Rp 23.444.650 (grosir warung) |
| Produk kritis | 5: `MINUM54`, `SEMB027`, `AMG001`, `RKK013`, `DET001` |

---

## API Contract: `dashboard_analytics_live.json`

Di-generate oleh `validate_supabase_e2e.py`, dikonsumsi Full-Stack.

| Key | Isi |
|-----|-----|
| `meta` | Metadata generate: `generated_at`, `source`, `periode_historis_hari`, `total_produk`, `total_produk_aktif`, `total_orders_web` |
| `top_produk_terlaris` | Produk terlaris: `code`, `name`, `code_cat`, `total_sold`, `retail_price`, `wholesale_price` |
| `kontribusi_kategori` | Agregat per kategori: `code_cat`, `name_cat`, `jumlah_produk`, `total_terjual`, `total_omset` |
| `low_stock_alerts` | Produk kritis: `code`, `name`, `code_cat`, `stock`, `rata_terjual_per_hari`, `estimasi_hari_habis`, `status_stok` |

<details>
<summary>Contoh payload</summary>

```json
{
  "meta": {
    "generated_at": "2026-12-05T13:11:00+00:00",
    "source": "supabase_production_terabulen",
    "periode_historis_hari": 61,
    "total_produk": 32,
    "total_produk_aktif": 25,
    "total_orders_web": 0
  },
  "top_produk_terlaris": [
    {
      "code": "SEMB027",
      "name": "INDOMIE AB",
      "code_cat": "MKN",
      "total_sold": 612,
      "retail_price": 3000,
      "wholesale_price": 2700
    }
  ],
  "kontribusi_kategori": [
    {
      "code_cat": "RKK",
      "name_cat": "Rokok",
      "jumlah_produk": 6,
      "total_terjual": 670,
      "total_omset": 8673000
    }
  ],
  "low_stock_alerts": [
    {
      "code": "MINUM54",
      "name": "TEH PUCUK",
      "code_cat": "MNM",
      "stock": 8,
      "rata_terjual_per_hari": 9.31,
      "estimasi_hari_habis": 0.9,
      "status_stok": "Kritis (Segera Restock)"
    }
  ]
}
```

</details>

**Handoff antar divisi:**

| Artefak | Konsumen |
|---------|----------|
| `dashboard_analytics_live.json` | Full-Stack |
| `katalog_produk_terabulen.{csv,json}` | Full-Stack, Gen AI (RAG) |
| `dataset_intent_chatbot.csv`, `intent_{train,test}.csv` | Gen AI |

---

## Troubleshooting

| Gejala | Penyebab | Solusi |
|--------|----------|--------|
| Timeout / gagal konek di Windows | Direct Connection (IPv6) atau Transaction Pooler (`6543`) | Pakai **Session Pooler**, port `5432` (IPv4). Transaction Pooler bermasalah dengan *prepared statement* SQLAlchemy |
| Error driver di Python 3.13 / Windows | `psycopg2` tidak kompatibel | Pakai `psycopg[binary]` dengan URI prefix `postgresql+psycopg://` |
| Login gagal karena password mengandung karakter spesial | URI tidak ter-encode | Sudah ditangani di skrip lewat `urllib.parse.quote_plus()` |

---
