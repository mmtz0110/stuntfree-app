import logging
import os

from app.config import Config

logger = logging.getLogger(__name__)


def build_adaptive_prompt(
    status: str,
    age_months: int,
    weight_kg: float,
    height_cm: float,
    gender: int,
    recovery_months: float,
) -> str:
    status_lower = status.lower()
    gender_name = "laki-laki" if gender == 1 else "perempuan"

    if "severely" in status_lower or "sangat pendek" in status_lower:
        focus = (
            "Prioritas: segera konsultasikan kondisi ini kepada dokter anak atau "
            "petugas gizi. Jelaskan pencegahan dan pemantauan yang dapat dilakukan "
            "orang tua sambil menunggu rujukan, tetapi jangan memberi diagnosis."
        )
        urgent_text = "segera"
    elif "pendek" in status_lower:
        focus = (
            "Prioritas: pencegahan penurunan lebih lanjut melalui jadwal makan yang "
            "teratur, pemenuhan gizi, pemantauan pertumbuhan, dan konsultasi gizi."
        )
        urgent_text = "pencegahan"
    else:
        focus = (
            "Prioritas: pertahankan status normal dengan pola makan bergizi, "
            "pemantauan rutin, aktivitas sesuai usia, dan imunisasi."
        )
        urgent_text = "pertahankan"

    return f"""Berperan sebagai pendamping kesehatan anak berbasis bukti.

Data pengukuran:
- Usia: {age_months} bulan
- Jenis kelamin: {gender_name}
- Berat: {weight_kg:.2f} kg
- Tinggi: {height_cm:.2f} cm
- Status: {status}
- Estimasi pemulihan: {recovery_months:g} bulan

Instruksi khusus:
{urgent_text.upper()}: {focus}

Tulis rekomendasi adaptif dalam Bahasa Indonesia yang mudah dipahami orang tua.
Jawab maksimal 5 poin ringkas. Cantumkan bahwa rekomendasi ini bukan pengganti pemeriksaan tenaga kesehatan.
Jangan mengubah status, usia, atau estimasi pemulihan yang sudah diberikan.
"""


def generate_adaptive_recommendation(
    status: str,
    age_months: int,
    weight_kg: float,
    height_cm: float,
    gender: int,
    recovery_months: float,
) -> str:
    api_key = os.getenv("GEMINI_API_KEY") or Config.GEMINI_API_KEY
    if not api_key:
        return _fallback_recommendation(status, recovery_months)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        try:
            prompt = build_adaptive_prompt(
                status, age_months, weight_kg, height_cm, gender, recovery_months
            )
            response = client.models.generate_content(
                model=os.getenv("GEMMA_MODEL", Config.GEMMA_MODEL),
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    max_output_tokens=350,
                    http_options=types.HttpOptions(timeout=30_000),
                ),
            )
            text = getattr(response, "text", None)
            if text:
                return text.strip()
        finally:
            client.close()
    except Exception as exc:
        logger.warning("Gemma recommendation failed: %s", exc)

    return _fallback_recommendation(status, recovery_months)


def _fallback_recommendation(status: str, recovery_months: float) -> str:
    if "Sangat Pendek" in status:
        return (
            "Segera konsultasikan kepada dokter anak atau petugas gizi. "
            "Pantau asupan, pertumbuhan, dan jadwal kunjungan secara teratur. "
            f"Estimasi pemulihan ilustratif: {recovery_months:g} bulan."
        )
    if "Pendek" in status:
        return (
            "Tingkatkan pencegahan dengan makanan bergizi seimbang, jadwal makan "
            "teratur, dan kunjungan pemantauan pertumbuhan. "
            f"Estimasi pemulihan ilustratif: {recovery_months:g} bulan."
        )
    return (
        "Pertahankan status normal dengan makanan bergizi, aktivitas sesuai usia, "
        "imunisasi, dan pengukuran pertumbuhan berkala."
    )
