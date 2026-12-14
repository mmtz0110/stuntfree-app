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