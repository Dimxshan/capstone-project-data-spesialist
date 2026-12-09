# Kamus Data (Data Dictionary) - Grosir Tera Bulen (Tim A26-CS075)

## 1. Sumber & Status Data
- **Data Primer (Referensi Asli):** 32 item barang terlaris beserta kode item, jenis kategori, satuan, volume penjualan, dan total omset dari laporan sistem kasir **IPOS 4.0** milik Grosir Tera Bulen (periode Oktober–November 2026).
- **Data Sintetis (Dummy Data):** Dataset `transaksi_harian_ipos.csv` dan `dataset_intent_chatbot.csv` merupakan data sintetis yang dibangkitkan menggunakan Python (`NumPy` & `Pandas`) untuk mensimulasikan riwayat transaksi harian (tanpa identitas pelanggan) dan kueri percakapan pelanggan, menyesuaikan karakteristik produk asli UMKM.
- **Keterbatasan Data:** Pola tanggal transaksi harian dan ambang batas stok awal pada data sintetis merupakan hasil simulasi statistik karena keterbatasan akses ekspor database lokal IPOS 4.0 milik UMKM.

## 2. Struktur Tabel Katalog Produk (`katalog_produk_terabulen`)
Digunakan oleh **Full-Stack** (seeding tabel `products` PostgreSQL) dan **AI Engineer** (sumber pengetahuan RAG ChromaDB).

| Nama Kolom | Tipe Data | Keterangan | Contoh Nilai |
| :--- | :--- | :--- | :--- |
| `kode_item` | String (PK) | Kode unik barang sesuai pencatatan IPOS 4.0 | `SEMB027` |
| `nama_item` | String | Nama produk yang dijual di toko | `INDOMIE AB` |
| `kode_jenis` | String | Kode singkatan kategori dari IPOS 4.0 (`MKN`, `MNM`, `CAM`, `RKK`, `DET`) | `MKN` |
| `kategori` | String | Deskripsi lengkap kategori produk | `Makanan & Mie Instan` |
| `satuan` | String | Satuan jual barang (`PCS`, `BKS` = Bungkus, `RCG` = Renceng) | `PCS` |
| `harga_eceran` | Integer | Harga jual satuan (Rupiah) untuk pembeli eceran umum | `3000` |
| `harga_warung` | Integer | Harga jual grosir (Rupiah) yang lebih murah untuk pembeli warung/toko kecil | `2700` |
| `stok_tersedia` | Integer | Jumlah stok barang yang tersedia saat ini | `85` |

## 3. Struktur Tabel Riwayat Transaksi (`transaksi_harian_ipos`)
Digunakan oleh **Data Science** untuk analisis tren penjualan, agregasi omset, dan deteksi stok menipis.

| Nama Kolom | Tipe Data | Keterangan | Contoh Nilai |
| :--- | :--- | :--- | :--- |
| `id_transaksi` | String (PK) | ID unik setiap baris transaksi | `TRX-1001` |
| `tanggal` | Date | Tanggal terjadinya transaksi (`YYYY-MM-DD`) | `2026-10-15` |
| `kode_item` | String (FK) | Referensi kode barang ke tabel katalog produk | `SEMB027` |
| `nama_item` | String | Nama barang yang dibeli | `INDOMIE AB` |
| `kategori` | String | Kategori barang | `Makanan & Mie Instan` |
| `tipe_pembeli` | String | Segmen pembeli (`Warung` atau `Eceran`) | `Warung` |
| `jumlah` | Integer | Kuantitas barang yang dibeli | `15` |
| `satuan` | String | Satuan unit barang | `PCS` |
| `harga_satuan` | Integer | Harga per unit sesuai segmen pembeli (Rupiah) | `2700` |
| `total_harga` | Integer | Hasil perkalian `jumlah * harga_satuan` (Rupiah) | `40500` |