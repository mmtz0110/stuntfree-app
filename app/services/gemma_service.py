from ml_handoff.services.gemma_service import gemma_service


def generate_adaptive_recommendation(
    status: str,
    age_months: int,
    weight_kg: float,
    height_cm: float,
    gender: int,
    recovery_months: float | None = None,
) -> str:
    result = gemma_service.generate_rekomendasi(
        official_category=status,
        usia_bulan=age_months,
        tinggi_cm=height_cm,
        jenis_kelamin=gender,
        berat_kg=weight_kg,
    )
    if result.get("degraded"):
        return result["message"]
    return result["teks"]
