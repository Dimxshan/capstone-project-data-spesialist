-- 1. Tabel Master Katalog Produk (Sesuai kolom katalog_produk_terabulen.csv)
CREATE TABLE products (
    kode_item VARCHAR(20) PRIMARY KEY,
    nama_item VARCHAR(100) NOT NULL,
    kode_jenis VARCHAR(10) NOT NULL,
    kategori VARCHAR(100) NOT NULL,
    satuan VARCHAR(10) NOT NULL,
    harga_eceran INT NOT NULL,
    harga_warung INT NOT NULL,
    stok_tersedia INT NOT NULL,
    total_terjual_historis INT DEFAULT 0,
    total_omset_historis BIGINT DEFAULT 0
);

-- 2. Tabel Riwayat Transaksi Harian (Sesuai kolom transaksi_harian_ipos.csv)
CREATE TABLE transactions (
    id_transaksi VARCHAR(20) PRIMARY KEY,
    tanggal DATE NOT NULL,
    kode_item VARCHAR(20) REFERENCES products(kode_item),
    nama_item VARCHAR(100) NOT NULL,
    kode_jenis VARCHAR(10) NOT NULL,
    kategori VARCHAR(100) NOT NULL,
    tipe_pembeli VARCHAR(20) NOT NULL,
    jumlah INT NOT NULL,
    satuan VARCHAR(10) NOT NULL,
    harga_satuan INT NOT NULL,
    total_harga BIGINT NOT NULL
);