# Data Science — Capstone Project A26-CS075 (Grosir Tera Bulen)

Dokumentasi teknis dan panduan penggunaan artefak divisi **Data Science** untuk sistem manajemen inventaris, analitik bisnis, dan dukungan *AI Chatbot* pada **UMKM Grosir Tera Bulen** (Cibiru, Bandung) dalam **Program Asah 2026 (Dicoding & GoTo)**.

---

## 1. Peran Data Science dalam Solusi Tim

UMKM Grosir Tera Bulen membutuhkan visibilitas stok yang akurat, pemantauan performa penjualan harian, serta otomasi layanan pelanggan untuk dua segmen pembeli utama (**Warung/Grosir** dan **Eceran**). Divisi Data Science berperan dalam:

1. **Pengolahan Data Primer (*Data Wrangling* & EDA):** Membersihkan dan menganalisis laporan penjualan kasir **IPOS 4.0** untuk merumuskan indikator bisnis dan rekomendasi *restock*.
2. **Penyediaan Kontrak Data Lintas Divisi:** Menyediakan master katalog produk dan *payload* JSON analitik bagi divisi **Full-Stack**, serta basis pengetahuan produk (*RAG*) dan dataset klasifikasi *intent* bagi divisi **Gen AI**.
3. **Validasi Database *End-to-End*:** Memastikan sinkronisasi dan ketepatan data pada database produksi **Supabase** (`terabulen`).
4. **Dasbor Pemantau Bisnis Interaktif:** Membangun dasbor berbasis **Streamlit** & **Plotly** yang terhubung langsung ke Supabase serta mendukung unggahan file manual (`.csv` / `.json`).

---

## 2. Sumber Data, Privasi & Keterbatasan

### A. Data Primer (Asli UMKM)
* **Sumber:** Laporan Penjualan Kasir **IPOS 4.0** Grosir Tera Bulen.
* **Periode:** 01 Oktober 2026 – 30 November 2026 (**61 hari**).
* **Privasi & Izin Data:** Data yang digunakan berupa rekapitulasi agregat penjualan per SKU barang, **tidak memuat data pribadi pelanggan (PII)**, dan digunakan secara resmi atas izin pemilik UMKM Grosir Tera Bulen untuk keperluan Program Asah 2026.
* **Cakupan & Catatan Kode:** Terdiri dari **32 produk asli** yang dikelompokkan ke dalam 5 kode kategori relasional pada tabel `categories`:
  * `CAM` — Sembako & Kebutuhan Pokok
  * `DET` — Sabun & Kebutuhan Rumah Tangga
  * `MKN` — Makanan & Mie Instan
  * `MNM` — Minuman & Kopi Sachet
  * `RKK` — Rokok
  > **Catatan Prefix SKU vs Kode Kategori:** Kode SKU produk (seperti `MINUM54`, `SEMB027`, `AMG001`) dipertahankan persis sesuai kode kasir asli IPOS 4.0 toko agar sinkron dengan operasional UMKM, sehingga *prefix*-nya berbeda dengan standarisasi kode kategori relasional (`MNM`, `MKN`, `CAM`).

### B. Data Sintetis (`dataset_intent_chatbot.csv`)
* **Label Data:** **Data Sintetis (*Synthetic Dataset*)** — dibuat menggunakan skrip Python (`02_generate_intent_dataset.ipynb`) karena UMKM belum memiliki log percakapan chatbot historis.
* **Cara Pembuatan:** Dibangkitkan dari pola templat pertanyaan pelanggan di domain Grosir Tera Bulen (mengacu pada 32 produk asli, satuan `PCS`/`BKS`/`RCG`, serta skenario harga warung vs eceran) dan dilabeli ke dalam **4 kelas *intent***:
  1. `produk` (tanya stok, harga, dan ketersediaan barang)
  2. `pemesanan` (niat order barang beserta jumlah)
  3. `keluhan` (komplain barang, pengiriman, atau kendala transaksi)
  4. `lainnya` (sapaan, jam buka, lokasi toko, dan pertanyaan umum)
* **Pembagian Data (*Train/Test Split*):** Menggunakan *stratified split* **80:20** dengan **0 duplikat persis (*exact duplicate*)** antara data latih dan uji:
  * `intent_train.csv`: **192 baris** (48 baris per kelas)
  * `intent_test.csv`: **48 baris** (12 baris per kelas)
* **Keterbatasan Data Sintetis:**
  * **Risiko *Near-Duplicate*:** Meskipun tidak ada kalimat yang identik persis antara *train* dan *test*, data berasal dari pola templat sehingga struktur kalimat tetap memiliki kemiripan tinggi.
  * **Ukuran Sampel Kecil:** Total 240 baris (12 sampel uji per kelas) berpotensi membuat skor evaluasi model terlihat terlalu optimis. Pelatihan dan pelaporan metrik evaluasi model (*F1-score* / akurasi) dikelola pada dokumentasi divisi **Gen AI**.
  * **Variasi Bahasa Alami:** Variasi *slang*, *typo* ekstrem, dan bahasa daerah belum sepenuhnya tercakup sehingga perlu dievaluasi berkala saat menerima percakapan riil.

> **Kamus Data (*Data Dictionary*):** Penjelasan lengkap seluruh kolom, tipe data, dan aturan validasi tersedia pada berkas [`kamus_data.md`](./kamus_data.md).

---

## 3. Aturan Bisnis & Ringkasan Temuan Validasi

*Snapshot validasi terakhir terhadap database Supabase (`terabulen`): **5 Desember 2026**.*

* **Aturan Harga Segmen:** `wholesale_price <= retail_price` (Harga Warung tidak boleh melebihi Harga Eceran). Hasil validasi: **0 pelanggaran**.
* **Rumus & Asumsi Peringatan Stok Kritis (*Low Stock Alert*):**
  * `rata_terjual_per_hari = ipos_sold_total / 61.0` *(menggunakan asumsi laju permintaan konstan berdasarkan rata-rata 61 hari)*.
  * `estimasi_hari_habis = stock / rata_terjual_per_hari` *(jika `ipos_sold_total = 0`, nilai diset ke `999.0` hari untuk mencegah pembagian nol)*.
  * Status **Kritis (Segera Restock)** aktif apabila **`stock <= 20`** ATAU **`estimasi_hari_habis <= 7` hari**.
  * **Cakupan & Batasan Ambang:** Evaluasi diterapkan pada **seluruh 32 produk** di database (termasuk item nonaktif di etalase web seperti `DET001`), dengan ambang batas seragam `stock <= 20` yang mencakup satuan campuran (`PCS`, `BKS`, dan `RCG`).
* **Ringkasan Metrik Tervalidasi (Snapshot 5 Desember 2026):**
  * **Total Produk Master:** 32 item (**25 aktif di etalase web**, 7 nonaktif karena `image_url` kosong).
  * **Total Kuantitas Terjual (61 Hari):** 5.111 unit *(agregasi gabungan lintas satuan `PCS`, `BKS`, dan `RCG`)*.
  * **Estimasi Omset Historis:** Rp 25.356.500 (harga eceran) / Rp 23.444.650 (simulasi grosir warung).
  * **Produk Status Kritis:** **5 produk** (`MINUM54` Teh Pucuk, `SEMB027` Indomie AB, `AMG001` Minyak Amago 250 ml, `RKK013` Magnum Bintang, dan `DET001` Ekonomi 2000).

---

## 4. Struktur Repositori & Panduan Lintas Divisi

```text
capstone-project/
├── 01_data_wrangling_dan_eda.ipynb   # Pembersihan data IPOS 4.0 & EDA
├── 02_generate_intent_dataset.ipynb  # Pembuatan & split dataset intent 4 kelas
├── app_dashboard.py                  # Dasbor interaktif Streamlit + Plotly
├── validate_supabase_e2e.py          # Skrip validasi end-to-end Supabase
├── dashboard_analytics_live.json     # Payload JSON live dari Supabase (untuk FS)
├── katalog_produk_terabulen.csv      # Master 32 produk bersih (CSV)
├── katalog_produk_terabulen.json     # Master 32 produk bersih (JSON untuk FS & AE)
├── dataset_intent_chatbot.csv        # Dataset intent lengkap (240 baris)
├── intent_train.csv                  # Data latih intent (192 baris)
├── intent_test.csv                   # Data uji intent (48 baris)
├── transaksi_harian_ipos.csv         # Data transaksi harian hasil olahan
├── data.sql                          # Referensi skema awal PostgreSQL
├── kamus_data.md                     # Kamus data (Data Dictionary)
├── requirements.txt                  # Daftar dependensi Python
├── .env.example                      # Templat variabel environment (tanpa kredensial)
├── .gitignore                        # Pengecualian .env, .venv, & cache
└── README.md                         # Dokumentasi divisi Data Science
```

### Contoh Kontrak Payload (`dashboard_analytics_live.json`)
Berikut ringkasan struktur JSON (1 sampel per *key*) yang dihasilkan `validate_supabase_e2e.py` untuk dikonsumsi divisi Full-Stack:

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

---

## 5. Cara Menjalankan Secara Lokal

### Prasyarat
* Python 3.10+ (diuji pada Python 3.13 / Windows)
* Kredensial database **Supabase Session Pooler** (IPv4, port `5432`)

### Langkah Instalasi & Eksekusi

1. **Aktifkan *virtual environment* dan instal dependensi dari `requirements.txt`:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Konfigurasi variabel environment:**
   Salin `.env.example` menjadi `.env`, lalu isi dengan kredensial database Supabase tim. File `.env` sudah masuk ke dalam `.gitignore` sehingga **tidak akan pernah ikut ter-*commit* ke repositori**.
   ```env
   SUPABASE_DB_USER=postgres.<PROJECT_REF>
   SUPABASE_DB_PASSWORD=<DATABASE_PASSWORD>
   SUPABASE_DB_HOST=<REGION>.pooler.supabase.com
   SUPABASE_DB_PORT=5432
   SUPABASE_DB_NAME=postgres
   ```

3. **Jalankan Validasi *End-to-End* Supabase:**
   ```bash
   python validate_supabase_e2e.py
   ```
   Skrip ini memverifikasi kecocokan tabel `products`, `categories`, `orders`, dan view `v_top_products`, lalu memperbarui `dashboard_analytics_live.json`.

4. **Jalankan Dasbor Interaktif Streamlit:**
   ```bash
   streamlit run app_dashboard.py
   ```
   Buka `http://localhost:8501` di browser. Pengguna dapat memilih mode **Live Database (Supabase)** atau **Unggah File (CSV / JSON)** melalui *sidebar*.

### Pratinjau Dasbor & Demo
* **Demo Online:** *(Akan diperbarui dengan URL Streamlit Community Cloud setelah proses deployment selesai)*
* **Tangkapan Layar:** Tersimpan pada folder Google Drive tim (`Capstone > Data_Spesialist > Dokumentasi_&_Data_Primer`).

---

## 6. Troubleshooting Singkat

* **Gagal konek ke Supabase (IPv6 / Timeout di Windows):** Pastikan menggunakan **Session Pooler (port `5432`)** yang mendukung IPv4, bukan *Direct Connection* (IPv6) maupun *Transaction Pooler* (port `6543`) yang dapat bermasalah pada sesi *prepared statement* SQLAlchemy.
* **Error driver PostgreSQL di Python 3.13 Windows:** Gunakan driver `psycopg[binary]` dengan prefix URI `postgresql+psycopg://` (bukan `psycopg2`).
* **Karakter spesial pada password database:** Skrip sudah menggunakan `urllib.parse.quote_plus()` untuk melakukan *percent-encoding* otomatis pada password.

---

## 7. Kontributor & Tim Capstone (`A26-CS075`)

* **Data Science Specialist (PIC):** Dimas Raditya Putra Handoko (`ds012b6y0460`)
* **Kolaborator Lintas Divisi:**
  * **Full-Stack:** Abdul Karim (Team Leader), Diah, Damar
  * **Gen AI / AI Engineer:** Aulia Safarina, Faiz Abdullah Fawaz