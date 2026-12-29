# Stuntfree

Aplikasi Flask untuk memantau pertumbuhan anak, mencatat pengukuran, memperkirakan status pertumbuhan, dan menghasilkan rekomendasi adaptif dengan Gemma AI.

## Fitur

- Registrasi dan login melalui Appwrite serta Flask-Login.
- Manajemen data anak berdasarkan pengguna yang login.
- Perhitungan usia anak dalam bulan berdasarkan tanggal lahir.
- Pengukuran berat dan tinggi dengan validasi server.
- Status pertumbuhan: Normal, Pendek, atau Sangat Pendek.
- Estimasi pemulihan dalam bulan.
- Riwayat pengukuran dalam tabel untuk setiap anak.
- Rekomendasi adaptif Gemma AI dengan fallback offline.
- CSRF protection dan logout berbasis POST.

## Struktur Root

```text
flask-app/
├── app/
│   ├── blueprints/
│   ├── models/
│   ├── services/
│   └── templates/
├── docs/
├── tests/
├── main.py
├── run.py
├── wsgi.py
├── requirements.txt
├── vercel.json
├── .env.example
└── .vercelignore
```

## Menjalankan Lokal

```bash
cd flask-app
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
```

Aplikasi tersedia di `http://127.0.0.1:5000`.

## Environment Variables

Isi nilai rahasia pada `.env` lokal atau environment variables Vercel. Jangan commit `.env`.

| Variable | Fungsi |
| --- | --- |
| `FLASK_SECRET_KEY` | Menandatangani sesi Flask |
| `APPWRITE_ENDPOINT` | Endpoint Appwrite |
| `APPWRITE_PROJECT_ID` | Project ID Appwrite |
| `APPWRITE_API_KEY` | Server API key Appwrite |
| `APPWRITE_DATABASE_ID` | Database ID Appwrite |
| `GEMINI_API_KEY` | API key Google Gemini Developer |
| `GEMMA_MODEL` | Model AI, default `gemma-4-26b-a4b-it` |
| `GEMMA_FALLBACK_MODEL` | Cadangan teks, default `gemini-3.1-flash-lite`. Isi kosong untuk menonaktifkan. |
| `GEMMA_TIMEOUT_MS` | Timeout per panggilan teks dalam milidetik, 1000–15000, default 10000. |
| `VERCEL_ANALYTICS_ENABLED` | Muat skrip Web Analytics Vercel jika `true`; aktifkan Web Analytics di dashboard Vercel terlebih dahulu. |
| `CHAT_FALLBACK_MODEL`, `SUMMARY_FALLBACK_MODEL` | Opsional. Mengganti cadangan umum khusus untuk chat atau ringkasan. |

Setiap permintaan teks mencoba maksimal dua model berbeda, masing-masing satu kali.
Rekomendasi yang ditolak validator hanya bisa diperbaiki oleh model cadangan jika belum dipakai.
Jika masih memakai `GEMMA_LAST_RESORT_MODEL`, nilainya menjadi cadangan saat `GEMMA_FALLBACK_MODEL` belum disetel.
Periksa variabel lama di server dan mulai ulang aplikasi setelah mengubah konfigurasi.
Pengukuran tetap tersimpan saat layanan AI gagal. Tombol **Coba lagi** memulai permintaan baru.

## Menjalankan Tes

```bash
python -m unittest discover -s tests -v
# Dengan pytest, sertakan juga pengujian model dan validasi.
python -m pytest -q tests ml_handoff/tests -o pythonpath=ml_handoff
```

## Deploy Vercel

Root repository harus menunjuk ke folder `flask-app`.

1. Hubungkan repository GitHub ke Vercel.
2. Set Root Directory menjadi `flask-app`.
3. Masukkan seluruh environment variable di Project Settings.
4. Untuk Analytics, aktifkan **Web Analytics** pada project di dashboard Vercel dan set `VERCEL_ANALYTICS_ENABLED=true`.
5. Deploy; entrypoint Vercel membaca `main:app` dari `main.py`.

Tabel Appwrite `growth_logs` sebaiknya memiliki kolom opsional `posisi_pengukuran` bertipe string. Aplikasi tetap menyimpan pengukuran bila kolom itu belum tersedia, tetapi posisi ukur tidak ikut tersimpan sampai kolom ditambahkan.

## Dokumentasi

Lihat [docs/README.md](docs/README.md) dan [docs/CHANGELOG.md](docs/CHANGELOG.md).
