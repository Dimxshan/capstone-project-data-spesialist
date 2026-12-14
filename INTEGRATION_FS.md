# Panduan Integrasi Dasbor Analitik — Divisi Full-Stack

Dokumen ini merupakan panduan resmi integrasi dasbor bisnis **Grosir Tera Bulen** (Tim Capstone **A26-CS075** — Divisi Data Science) ke halaman **Admin Web (React + Tailwind CSS)**.

---

## 1. Template URL Deployment

Setelah aplikasi dideploy di **Streamlit Community Cloud**, ganti `<STREAMLIT_APP_URL>` dengan domain aplikasi (contoh: `terabulen-analytics.streamlit.app`).

| Mode | Template URL | Kegunaan |
|------|--------------|----------|
| **Embed (Iframe)** | `https://<STREAMLIT_APP_URL>/?embed=true` | Disematkan langsung di halaman Admin Web. Padding atas/bawah otomatis diperkecil agar pas di dalam `<iframe>`. |
| **Layar Penuh (Fullscreen)** | `https://<STREAMLIT_APP_URL>` | Tautan tombol **"Buka Layar Penuh"** untuk pengalaman maksimal di desktop maupun ponsel. |

### Rekomendasi Environment Variable Frontend

Simpan base URL di `.env` proyek React agar mudah diganti tanpa mengubah komponen:

```env
# Vite (React)
VITE_STREAMLIT_DASHBOARD_URL=https://<STREAMLIT_APP_URL>

# Next.js (jika menggunakan Next.js)
# NEXT_PUBLIC_STREAMLIT_DASHBOARD_URL=https://<STREAMLIT_APP_URL>
```

---

## 2. Komponen React + Tailwind CSS (Siap Copy-Paste)

Komponen `AnalyticsDashboardEmbed.jsx` di bawah ini sudah mencakup:
- `<iframe>` responsif dengan tinggi adaptif (desktop & mobile)
- *Loading state* + catatan **cold start 10–30 detik** (khusus Streamlit Community Cloud Free Tier saat aplikasi baru bangun dari mode tidur)
- Tombol **"Buka Layar Penuh"** (sangat disarankan untuk pengguna ponsel) dan tombol muat ulang

```jsx
import { useState } from "react";

const BASE_DASHBOARD_URL = (
  import.meta.env.VITE_STREAMLIT_DASHBOARD_URL ||
  "https://<STREAMLIT_APP_URL>"
).replace(/\/+$/, "");

export default function AnalyticsDashboardEmbed() {
  const [isLoading, setIsLoading] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);

  const embedUrl = `${BASE_DASHBOARD_URL}/?embed=true`;
  const fullscreenUrl = BASE_DASHBOARD_URL;

  const handleReload = () => {
    setIsLoading(true);
    setReloadKey((prev) => prev + 1);
  };

  return (
    <section className="w-full space-y-4">
      {/* Header & Aksi Cepat */}
      <div className="flex flex-col gap-3 rounded-xl border border-slate-700/60 bg-slate-900 p-4 text-slate-100 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold tracking-tight">
            Dashboard Analitik Bisnis — Grosir Tera Bulen
          </h2>
          <p className="text-sm text-slate-400">
            Sinkronisasi live Supabase • Cache query 5 menit (klik{" "}
            <span className="font-medium text-slate-200">Refresh Data Live</span>{" "}
            di sidebar dasbor untuk pembaruan instan).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleReload}
            className="inline-flex items-center justify-center rounded-lg border border-slate-600 bg-slate-800 px-3.5 py-2 text-sm font-medium text-slate-200 transition hover:bg-slate-700"
          >
            Muat Ulang
          </button>
          <a
            href={fullscreenUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center justify-center rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-sky-500"
          >
            Buka Layar Penuh ↗
          </a>
        </div>
      </div>

      {/* Anjuran Khusus Pengguna Ponsel */}
      <div className="rounded-lg border border-sky-500/30 bg-sky-950/40 px-4 py-2.5 text-xs text-sky-200 sm:hidden">
        Untuk tampilan grafik dan tabel yang lebih lega di layar ponsel, gunakan
        tombol <strong>Buka Layar Penuh</strong> di atas.
      </div>

      {/* Container Iframe + Loading State Cold Start */}
      <div className="relative overflow-hidden rounded-xl border border-slate-700/60 bg-slate-950 shadow-lg">
        {isLoading && (
          <div className="absolute inset-0 z-10 flex flex-col items-center justify-center gap-3 bg-slate-950/90 p-6 text-center backdrop-blur-sm">
            <div className="h-9 w-9 animate-spin rounded-full border-4 border-slate-700 border-t-sky-400" />
            <div className="max-w-md space-y-1">
              <p className="text-sm font-semibold text-slate-100">
                Memuat Dashboard Analitik...
              </p>
              <p className="text-xs leading-relaxed text-slate-400">
                Server Streamlit Community Cloud (Free Tier) mungkin memerlukan{" "}
                <strong className="text-slate-200">10–30 detik</strong> saat{" "}
                <em>cold start</em> pertama kali. Mohon tunggu sebentar atau buka
                di tab baru jika belum tampil.
              </p>
            </div>
          </div>
        )}

        <iframe
          key={reloadKey}
          src={embedUrl}
          title="Dashboard Bisnis Grosir Tera Bulen"
          onLoad={() => setIsLoading(false)}
          className="h-[78vh] min-h-[680px] w-full border-0 md:min-h-[820px]"
          loading="lazy"
          allow="clipboard-write"
          referrerPolicy="strict-origin-when-cross-origin"
        />
      </div>
    </section>
  );
}
```

> **Catatan Keamanan Browser:** Jika Admin Web menggunakan header `Content-Security-Policy` (CSP), pastikan directive `frame-src` mengizinkan domain `https://*.streamlit.app`.

---

## 3. Opsi Konsumsi Payload `dashboard_analytics_live.json` (KPI Native)

Jika tim Full-Stack ingin menampilkan **kartu KPI ringkas secara native** di halaman utama Admin (sebelum admin membuka tab Analitik penuh / iframe), konsumsi payload `dashboard_analytics_live.json` (dihasilkan oleh `validate_supabase_e2e.py`).

### Struktur Kunci Payload

| Key | Tipe | Deskripsi & Field Utama |
|-----|------|-------------------------|
| `meta` | Object | `generated_at`, `source`, `periode_historis_hari` (`61`), `total_produk`, `total_produk_aktif`, `total_orders_web` |
| `top_produk_terlaris` | Array | Top 10 produk (`code`, `name`, `code_cat`, `total_sold`, `retail_price`, `wholesale_price`) |
| `kontribusi_kategori` | Array | Agregat 5 kategori (`code_cat`, `name_cat`, `jumlah_produk`, `total_terjual`, `total_omset`) |
| `low_stock_alerts` | Array | Daftar produk berstatus kritis (`code`, `name`, `code_cat`, `stock`, `rata_terjual_per_hari`, `estimasi_hari_habis`, `status_stok`) |

### Contoh Ringkas Mapping KPI di React

```jsx
// Contoh membaca payload dari endpoint/static JSON atau hasil sinkronisasi backend
function extractAdminKpi(analyticsJson) {
  const totalUnitTerjual = analyticsJson.kontribusi_kategori.reduce(
    (sum, k) => sum + k.total_terjual,
    0
  );
  const totalEstimasiOmset = analyticsJson.kontribusi_kategori.reduce(
    (sum, k) => sum + k.total_omset,
    0
  );

  return {
    totalProduk: analyticsJson.meta.total_produk,
    totalProdukAktif: analyticsJson.meta.total_produk_aktif,
    totalOrdersWeb: analyticsJson.meta.total_orders_web,
    totalUnitTerjual,
    totalEstimasiOmset,
    jumlahStokKritis: analyticsJson.low_stock_alerts.length,
    topProduk: analyticsJson.top_produk_terlaris[0] ?? null,
    updatedAt: analyticsJson.meta.generated_at,
  };
}
```

---

## 4. Catatan Sinkronisasi Data & Aturan Bisnis

1. **Status 3 Item Kasir Ketengan (`is_active = false`)**:
   - Tiga item berikut merupakan item jual eceran/ketengan kasir IPOS 4.0 yang **WAJIB tetap `is_active = false` di etalase publik** (tidak ditampilkan untuk checkout pelanggan web), namun **JANGAN dihapus** dari tabel `products` karena menyumbang histori penjualan primer:
     - `JJN001` — `ECER 1000`
     - `JJN003` — `ECER 2000`
     - `RKKECER01` — `ROKO ECER FILTER`
   - Di dasbor Streamlit, admin tetap dapat memfilter produk **Aktif di Web** maupun **Nonaktif (Ketengan / Foto Kosong)** melalui dropdown **Status Etalase Web** di sidebar.
2. **Aturan Perhitungan Bisnis yang Dikunci**:
   - **Laju penjualan harian:** `rata_terjual_per_hari = ipos_sold_total / 61` (periode primer IPOS 4.0: `01/10/2026 – 30/11/2026`, tepat 61 hari).
   - **Validasi harga:** `wholesale_price <= retail_price` (harga grosir warung tidak boleh melebihi harga eceran).
   - **Flag Stok Kritis:** Status `Kritis (Segera Restock)` aktif jika `stock <= 20` **ATAU** `estimasi_hari_habis <= 7`.
3. **Cache & Koneksi Database**:
   - Dasbor terhubung ke Supabase melalui **Session Pooler (port `5432`, `sslmode=require`)** dengan caching `@st.cache_data(ttl=300)` (5 menit) agar tidak membebani pool koneksi saat banyak admin membuka halaman.
   - Jika koneksi Supabase sementara gagal atau timeout, dasbor otomatis beralih ke mode *fallback* menggunakan `katalog_produk_terabulen.csv` dengan pesan peringatan ramah pengguna (tanpa *crash*).
