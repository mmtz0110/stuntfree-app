from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


MIN_WEIGHT_KG = 0.5
MAX_WEIGHT_KG = 50.0
MIN_HEIGHT_CM = 30.0
MAX_HEIGHT_CM = 150.0
MAX_ABSOLUTE_Z_SCORE = 5.0


def parse_weight_kg(value) -> float:
    text = str(value).strip()
    if "," in text:
        if "." in text or text.count(",") != 1:
            raise ValueError("Format berat badan tidak valid.")
        text = text.replace(",", ".")
    try:
        weight = Decimal(text)
        if not weight.is_finite():
            raise ValueError("Berat badan harus berupa angka yang valid.")
        return float(weight.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    except InvalidOperation as exc:
        raise ValueError("Berat badan harus berupa angka yang valid.") from exc


def validate_measurement_age_and_gender(age_months: int, gender: int) -> None:
    if age_months < 0:
        raise ValueError(f"Usia hasil perhitungan tidak valid: {age_months} bulan.")
    if age_months > 59:
        raise ValueError(
            f"Usia anak saat ini {age_months} bulan; pengukuran hanya mendukung "
            "anak usia 0-59 bulan."
        )
    if gender not in (0, 1):
        raise ValueError("Kode jenis kelamin tidak valid; harus 0 atau 1.")


def validate_measurement_values(
    age_months: int, weight_kg: float, height_cm: float, gender: int
) -> None:
    validate_measurement_age_and_gender(age_months, gender)
    if not MIN_WEIGHT_KG <= weight_kg <= MAX_WEIGHT_KG:
        raise ValueError(
            f"Berat badan di luar rentang wajar ({MIN_WEIGHT_KG}-{MAX_WEIGHT_KG} kg)."
        )
    if not MIN_HEIGHT_CM <= height_cm <= MAX_HEIGHT_CM:
        raise ValueError(
            f"Tinggi badan di luar rentang wajar ({MIN_HEIGHT_CM}-{MAX_HEIGHT_CM} cm)."
        )


def validate_classification_zscores(classification: dict) -> None:
    """Reject measurements whose reference estimates strongly suggest a typo."""
    indicators = classification.get("indikator", {})
    for result in indicators.values():
        score = result.get("z_score_estimate")
        if score is None:
            continue
        score = float(score)
        if score > MAX_ABSOLUTE_Z_SCORE or score < -MAX_ABSOLUTE_Z_SCORE:
            label = result.get("label", "indikator pertumbuhan")
            raise ValueError(
                f"Hasil {label} berada di luar rentang kewajaran "
                f"({score:+.2f} SD). Periksa kembali berat, tinggi, posisi, "
                "dan tanggal pengukuran sebelum menyimpan."
            )
