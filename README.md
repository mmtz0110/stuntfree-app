# Stuntfree

Stuntfree adalah aplikasi Flask untuk memantau pertumbuhan anak, mencatat pengukuran, memperkirakan status pertumbuhan, dan menghasilkan rekomendasi adaptif berbasis Gemma AI.

## Fitur

- Registrasi dan login pengguna dengan Flask-Login serta Appwrite Account.
- Profil pengguna dan data anak tersimpan melalui Appwrite TablesDB.
- Perhitungan usia anak dalam bulan berdasarkan tanggal lahir.
- Pengukuran berat dan tinggi pada rentang usia yang didukung.
- Status pertumbuhan: `Normal`, `Pendek (Stunted)`, atau `Sangat Pendek (Severely Stunted)`.
- Estimasi pemulihan dalam bulan.
- Rekomendasi adaptif melalui `gemma-4-26b-a4b-it` dengan fallback jika API tidak tersedia.
- Tabel riwayat pengukuran untuk setiap anak.
- CSRF protection dan route logout berbasis POST.

## Struktur

```text
.
├── flask-app/
│   ├── app/
│   │   ├── blueprints/
│   │   ├── models/
│   │   ├── services/
│   │   ├── templates/
│   │   └── __init__.py
│   ├── tests/
│   ├── requirements.txt
│   └── run.py
├── docs/
├── main.py
├── pyproject.toml
├── vercel.json
├── .env.example
└── .vercelignore
```

## Instalasi Lokal

```bash
cd flask-app
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env
python run.py
```

Aplikasi lokal tersedia di `http://127.0.0.1:5000`.

## Environment Variables

Tidak commit nilai rahasia ke Git.

| Variable | Fungsi |
| --- | --- |
| `FLASK_SECRET_KEY` | Menandatangani sesi Flask |
| `APPWRITE_ENDPOINT` | Endpoint Appwrite |
| `APPWRITE_PROJECT_ID` | Project Appwrite |
| `APPWRITE_API_KEY` | API key server Appwrite |
| `APPWRITE_DATABASE_ID` | Database Appwrite |
| `GEMINI_API_KEY` | API key Google Gemini Developer |
| `GEMMA_MODEL` | Model AI, default `gemma-4-26b-a4b-it` |

## Menjalankan Tes

```bash
cd flask-app
python -m unittest discover -s tests -v
```

## Deploy Vercel

1. Deploy root repository, bukan hanya folder `flask-app`.
2. Pastikan dependency tersedia di root atau [flask-app/requirements.txt](flask-app/requirements.txt).
3. Masukkan environment variable pada Project Settings Vercel.
4. Vercel memakai [main.py](main.py) sebagai entrypoint melalui [pyproject.toml](pyproject.toml).

## Dokumentasi

Dokumentasi perubahan tersedia di [docs](docs).
