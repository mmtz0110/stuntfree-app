# Changelog dan Perubahan Sistem

Tanggal pembaruan: 15 Desember 2026

## Ringkasan

Aplikasi sekarang menjadi root proyek Flask mandiri yang dapat dijalankan lokal atau dideploy ke Vercel. Perubahan mencakup autentikasi, pengelolaan anak, pengukuran otomatis, rekomendasi Gemma AI, keamanan, dan konfigurasi deployment.

## 1. Struktur Root

Folder `flask-app` menjadi root repository:

- `main.py` menjadi entrypoint Vercel.
- `run.py` tetap menjadi entrypoint untuk menjalankan server lokal.
- `requirements.txt` berisi seluruh dependency runtime.
- `pyproject.toml` berisi metadata Python dan entrypoint Vercel.
- `vercel.json` mengatur bundle function.
- `.env.example` menjadi daftar variabel yang perlu disediakan.
- `README.md` dan `docs/` tersedia dari root folder.

## 2. Autentikasi

- Registrasi melalui Appwrite Account.
- Profil pengguna disimpan pada tabel `users`.
- Login menggunakan Flask-Login.
- Dashboard dan halaman anak dilindungi login.
- Logout menggunakan POST.

## 3. Pengelolaan Anak

- Data anak menyertakan nama, tanggal lahir, jenis kelamin, dan pemilik.
- User hanya dapat mengakses anak miliknya.
- Usia dihitung otomatis dari tanggal lahir hingga tanggal pengukuran.
- Rentang pengukuran mendukung usia 0 sampai 59 bulan.

## 4. Pengukuran

- Berat dan tinggi divalidasi sebelum disimpan.
- Status dan estimasi durasi dihitung oleh `MLService`.
- Estimasi pemulihan disimpan dalam satuan bulan.
- Tabel riwayat tersedia pada ringkasan dan detail setiap anak.

Status saat ini:

- `Normal`
- `Pendek (Stunted)`
- `Sangat Pendek (Severely Stunted)`

Status dan durasi saat ini menggunakan heuristik placeholder, bukan model WHO Z-score atau model terlatih yang tervalidasi.

## 5. Gemma AI

- SDK `google-genai` digunakan melalui `GemmaService`.
- Model default: `gemma-4-26b-a4b-it`.
- Prompt menyesuaikan rekomendasi berdasarkan status, usia, berat, tinggi, jenis kelamin, dan durasi pemulihan.
- Rekomendasi disimpan pada tabel `ai_recommendations`.
- Jika API key atau API Gemma gagal, sistem menggunakan fallback lokal.
- Gemini hanya menghasilkan rekomendasi; status dan durasi tetap ditentukan oleh `MLService`.

## 6. Keamanan

- Environment secret tidak dicantumkan dalam file source.
- CSRF protection aktif pada form mutasi.
- Nilai pengukuran divalidasi di server.
- Kepemilikan anak diperiksa pada setiap route data anak.
- Logout menggunakan POST dan sesi dibersihkan saat keluar.

## 7. Appwrite

Tables yang digunakan:

- `users`
- `children`
- `growth_logs`
- `ai_recommendations`

Appwrite client dibuat lazy agar halaman publik tetap dapat dimuat meskipun credential API belum tersedia.

## 8. Vercel

Konfigurasi deploy tersedia dari root `flask-app`:

- Entry point: `main:app`
- Python: `>=3.12`
- Dependencies: `requirements.txt`
- Environment variables: lihat `.env.example`
- Bundle exclusions: `venv`, `tests`, cache, dan file Git

Saat deploy dari GitHub:

1. Set Repository Root/Root Directory ke `flask-app`.
2. Tambahkan seluruh environment variable pada Vercel.
3. Jangan upload `.env` ke GitHub.
4. Redeploy setelah environment variable berubah.

## 9. Pengujian

Tes mencakup usia, validasi pengukuran, status growth, Appwrite startup, prompt Gemma, CSRF, dan health/login routes.

```bash
python -m unittest discover -s tests -v
```
