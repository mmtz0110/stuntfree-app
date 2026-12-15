# StuntFree — ML / AI Handoff

Paket ini berisi bagian **ML + AI** saja. Route, `app.py`, `database`, dan Postman
milik tim backend dan **tidak** disertakan.

Commit sumber: `5cba282`.

## Isi paket

```
machine_learning/classifiers/   4 model XGBoost + metadata
references/                     tabel Permenkes No. 2/2020 (4 file)
rule_based_permenkes.py         mesin aturan resmi
services/classifier_service.py  loader + prediksi 4 model
services/rule_engine_service.py klasifikasi resmi 4 indikator
services/growth_service.py      z-score TB/U, growth rate, estimasi waktu
services/gemma_service.py       prompt Gemma terpusat
services/ai_validation.py       validasi output Gemma
tests/test_gemma_safety.py      30 test keamanan Gemma
tests/test_growth.py            test growth monitoring
```

## Dependency

```
numpy  pandas  scikit-learn  xgboost  joblib  google-genai
```

Versi yang diverifikasi: Python 3.13, xgboost 3.4.1, scikit-learn 1.9.1, joblib 1.6.0.

## Kontrak model

Urutan fitur **wajib** sama dengan metadata:

| Task | File | Fitur |
|---|---|---|
| `pb_tb_u` | `xgb_pbu_tbu.pkl` | `usia_bulan, sex_code, tinggi_cm` |
| `bb_u` | `xgb_bbu.pkl` | `usia_bulan, sex_code, berat_kg` |
| `bb_pb_tb` | `xgb_bb_pb_tb.pkl` | `usia_bulan, sex_code, tinggi_cm, berat_kg` |
| `imt_u` | `xgb_imtu.pkl` | `usia_bulan, sex_code, tinggi_cm, berat_kg, imt` |

```
imt      = berat_kg / (tinggi_cm / 100) ** 2
sex_code = 0 (female), 1 (male)
```

Pemakaian:

```python
from services.classifier_service import predict
predict(usia_bulan, jenis_kelamin, tinggi_cm, berat_kg)
# jenis_kelamin: 0 = Laki-laki, 1 = Perempuan
```

Mengembalikan `predictions`, `skipped`, `role: "cross_check_only"`.
Berat kosong → `bb_u`, `bb_pb_tb`, `imt_u` masuk `skipped` (tidak diimputasi).

## Klasifikasi resmi

XGBoost **hanya cross-check**. Sumber klasifikasi resmi:

```python
from services.rule_engine_service import classify_all
classify_all(usia_bulan, jenis_kelamin, tinggi_cm, posisi, berat_kg=None)
```

`posisi` wajib: `"telentang"` atau `"berdiri"` (koreksi ±0.7 cm).
Tanpa berat badan, PB/U atau TB/U tetap dihitung.

## Gemma

```python
from services.gemma_service import gemma_service
gemma_service.generate_rekomendasi(official_category, usia_bulan, tinggi_cm, jenis_kelamin, z_score=None)
gemma_service.chat_konsultasi(pesan, child_context, history_list)
gemma_service.analisis_foto_makanan(image_bytes, mime_type, usia_bulan, kategori)
gemma_service.generate_menu_lokal(usia_bulan, budget, kategori, batasan_diet)
gemma_service.generate_wa_reminder(nama_anak, tindakan, konteks)
```

Semua mengembalikan dict dengan `degraded` (`True` = fallback aman).
Gemma tidak boleh mengubah klasifikasi resmi; pelanggaran ditolak
`services/ai_validation.py` dan diganti fallback.

Env: `GEMINI_API_KEY`, opsional `GEMINI_MODEL` (default `gemma-4-26b-a4b-it`).

## Menjalankan test

Dari root repo baru (folder yang memuat `services/`, `references/`):

```bash
python -m pytest tests/test_growth.py tests/test_gemma_safety.py -q
```

## Catatan model

Empat `.pkl` ini adalah hasil ekspor ulang dari format JSON yang terverifikasi.
`.pkl` lama gagal dimuat (`input stream corrupted`) meskipun byte-nya identik
dengan aslinya. File sekarang sudah diuji: `joblib.load` normal dan prediksi benar.

Validasi: 18 bulan, 75 cm, 8.5 kg →
`pb_tb_u Normal`, `bb_u Berat badan normal`, `bb_pb_tb Gizi baik`, `imt_u Gizi baik`.

## Batasan

- Model meniru label mesin aturan; agreement bukan akurasi klinis.
- Tidak ada child ID di data latih → potensi kebocoran antarbaris tidak bisa disingkirkan.
- Tabel referensi konsisten internal (CSV↔JSON) tetapi belum diverifikasi baris-per-baris
  terhadap lampiran PDF resmi.
- Z-score adalah estimasi interpolasi linear, bukan nilai LMS resmi.
