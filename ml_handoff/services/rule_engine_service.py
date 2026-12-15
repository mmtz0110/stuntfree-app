"""Rule-Based Permenkes classification for all four indicators.

Official source of truth. XGBoost and Gemma may explain or compare with this
output, never replace it.
"""
from __future__ import annotations

from typing import Any

if __package__ == "services":
    from rule_based_permenkes import calculate_bmi, normalize_measurement
    from services.growth_service import GrowthDataError, position_name, refs, sex_name
else:
    from ..rule_based_permenkes import calculate_bmi, normalize_measurement
    from .growth_service import GrowthDataError, position_name, refs, sex_name

INDICATORS = ("pb_tb_u", "bb_u", "bb_pb_tb", "imt_u")
LABELS = {
    "pb_tb_u": "PB/U atau TB/U",
    "bb_u": "BB/U",
    "bb_pb_tb": "BB/PB atau BB/TB",
    "imt_u": "IMT/U",
}


def classify_all(usia_bulan: Any, jenis_kelamin: Any, tinggi_cm: Any,
                 posisi: Any, berat_kg: Any = None) -> dict:
    """Return every applicable indicator with its official category.

    Missing weight is allowed: PB/U or TB/U is still produced and the
    weight-dependent indicators are reported as unavailable, never imputed.
    """
    try:
        age = int(usia_bulan)
    except (TypeError, ValueError) as exc:
        raise GrowthDataError("usia_bulan harus berupa angka.") from exc
    if not 0 <= age <= 60:
        raise GrowthDataError("usia_bulan harus 0-60.")

    sex = sex_name(jenis_kelamin)
    engine_position = position_name(posisi)
    try:
        height = float(tinggi_cm)
    except (TypeError, ValueError) as exc:
        raise GrowthDataError("tinggi_cm harus berupa angka.") from exc
    if not 40.0 <= height <= 130.0:
        raise GrowthDataError("tinggi_cm harus berada pada rentang 40-130 cm.")

    weight = None
    if berat_kg not in (None, ""):
        try:
            weight = float(berat_kg)
        except (TypeError, ValueError) as exc:
            raise GrowthDataError("berat_badan harus berupa angka.") from exc
        if not 2.0 <= weight <= 30.0:
            raise GrowthDataError("berat_badan harus berada pada rentang 2-30 kg.")

    engine = refs()
    corrected, note = normalize_measurement(age, height, engine_position)
    young = age <= 24
    results: dict[str, Any] = {}
    unavailable: dict[str, str] = {}

    def record(name: str, result, reference: str) -> None:
        results[name] = {
            "indicator": name,
            "label": LABELS[name],
            "category": result.category,
            "z_score_estimate": round(float(result.z_score_estimate), 2),
            "z_is_estimate": True,
            "extrapolated": bool(result.extrapolated),
            "reference_key": reference,
        }

    try:
        record("pb_tb_u", engine.result_age("pb_u" if young else "tb_u", age, sex, corrected),
               "pb_u" if young else "tb_u")
    except ValueError as exc:
        unavailable["pb_tb_u"] = str(exc)

    if weight is None:
        for name in ("bb_u", "bb_pb_tb", "imt_u"):
            unavailable[name] = "berat badan tidak tersedia; tidak diimputasi."
    else:
        try:
            record("bb_u", engine.result_age("bb_u", age, sex, weight), "bb_u")
        except ValueError as exc:
            unavailable["bb_u"] = str(exc)
        try:
            record("bb_pb_tb", engine.result_length("bb_pb" if young else "bb_tb", sex, corrected, weight),
                   "bb_pb" if young else "bb_tb")
        except ValueError as exc:
            unavailable["bb_pb_tb"] = str(exc)
        try:
            bmi = calculate_bmi(weight, corrected)
            record("imt_u", engine.result_age("imt_u", age, sex, bmi), "imt_u")
        except ValueError as exc:
            unavailable["imt_u"] = str(exc)

    return {
        "usia_bulan": age,
        "jenis_kelamin": sex,
        "tinggi_cm": height,
        "tinggi_terkoreksi_cm": round(corrected, 4),
        "posisi_pengukuran": engine_position,
        "koreksi": note,
        "berat_badan": weight,
        "indikator": results,
        "tidak_tersedia": unavailable,
        "bmi": None if weight is None else round(calculate_bmi(weight, corrected), 4),
        "source": engine.standards.get("source"),
        "classification_source": "rule_based_permenkes",
        "disclaimer": (
            "Klasifikasi resmi berasal dari mesin aturan Permenkes No. 2 Tahun 2020. "
            "Z-score adalah estimasi interpolasi, bukan nilai LMS resmi."
        ),
    }
