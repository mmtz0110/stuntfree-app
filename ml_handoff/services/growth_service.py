"""Growth monitoring: Z-score TB/U trend and rule-based time-to-target estimate.

Scope
-----
This module does **not** classify stunting. The Permenkes rule-based engine is the
only authority for classification; this module consumes its Z-score and answers a
different question: how fast is the Z-score moving, and at that observed rate how
long until it reaches the normal boundary?

No regressor is used. No growth rate is defaulted. When the data cannot support an
estimate, the answer is ``null`` with an explicit status.
"""
from __future__ import annotations

import os
from datetime import date, datetime
from functools import lru_cache
from typing import Any, Iterable

if __package__ == "services":
    from rule_based_permenkes import PermenkesReferences, normalize_measurement
else:
    from ..rule_based_permenkes import PermenkesReferences, normalize_measurement

Z_TARGET = -2.0
DAYS_PER_MONTH = 30.4375  # mean Gregorian month, used to convert day gaps

# Status vocabulary (required to be consistent across the API).
INSUFFICIENT_DATA = "insufficient_data"
TARGET_REACHED = "target_reached"
ESTIMATED = "estimated"
NO_POSITIVE_GROWTH = "no_positive_growth"
DECLINING = "declining"

POSITION_MAP = {"telentang": "recumbent", "berdiri": "standing"}
SD_LABELS = (
    ("Sangat pendek", float("-inf"), -3.0),
    ("Pendek", -3.0, -2.0),
    ("Normal", -2.0, 3.0),
    ("Tinggi", 3.0, float("inf")),
)

REFERENCES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "references")


@lru_cache(maxsize=1)
def refs() -> PermenkesReferences:
    stem = os.path.join(REFERENCES_DIR, "permenkes_2020_")
    return PermenkesReferences(
        stem + "age_standards.csv",
        stem + "length_standards.csv",
        stem + "standards.json",
    )


class GrowthDataError(ValueError):
    """Raised when the submitted measurement cannot be used honestly."""


def parse_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip()[:10])
        except ValueError as exc:
            raise GrowthDataError(f"tanggal_ukur tidak valid: {value!r}") from exc
    raise GrowthDataError("tanggal_ukur wajib diisi dengan format YYYY-MM-DD.")


def age_in_months(dob: date, measured: date) -> int:
    """Completed months between two dates."""
    if measured < dob:
        raise GrowthDataError("Tanggal ukur sebelum tanggal lahir.")
    months = (measured.year - dob.year) * 12 + measured.month - dob.month - (measured.day < dob.day)
    if months < 0 or months > 60:
        raise GrowthDataError("Usia di luar rentang referensi 0-60 bulan.")
    return months


def sex_name(jenis_kelamin: Any) -> str:
    """Backend convention: 0 = Laki-laki (male), 1 = Perempuan (female)."""
    text = str(jenis_kelamin).strip().lower()
    if text in {"0", "l", "laki-laki", "laki laki", "male", "pria"}:
        return "male"
    if text in {"1", "p", "perempuan", "female", "wanita"}:
        return "female"
    raise GrowthDataError("jenis_kelamin harus 0 (Laki-laki) atau 1 (Perempuan).")


def position_name(posisi: Any) -> str:
    """Map the Indonesian form value to the engine's position name.

    A missing position is rejected: correcting an unrecorded position would be
    fabricating data.
    """
    if posisi is None or str(posisi).strip() == "":
        raise GrowthDataError(
            "posisi_pengukuran wajib diisi (telentang atau berdiri); "
            "posisi tidak boleh diasumsikan."
        )
    key = str(posisi).strip().lower()
    if key not in POSITION_MAP:
        raise GrowthDataError("posisi_pengukuran harus 'telentang' atau 'berdiri'.")
    return POSITION_MAP[key]


def sd_category(z: float) -> str:
    """Interpretation label for a TB/U Z-score (display only)."""
    for label, low, high in SD_LABELS:
        if low <= z < high:
            return label
    return "Tinggi"


def compute_tb_u(dob: date, jenis_kelamin: Any, tanggal_ukur: date,
                 tinggi_cm: Any, posisi: Any) -> dict[str, Any]:
    """Correct the height and score PB/U or TB/U with the Permenkes engine."""
    sex = sex_name(jenis_kelamin)
    engine_position = position_name(posisi)
    measured = parse_date(tanggal_ukur)
    age = age_in_months(dob, measured)

    try:
        height = float(tinggi_cm)
    except (TypeError, ValueError) as exc:
        raise GrowthDataError("tinggi_cm harus berupa angka.") from exc
    if not 40.0 <= height <= 130.0:
        raise GrowthDataError("tinggi_cm harus berada pada rentang 40-130 cm.")

    corrected, _note = normalize_measurement(age, height, engine_position)
    index = "pb_u" if age <= 24 else "tb_u"
    result = refs().result_age(index, age, sex, corrected)

    return {
        "usia_bulan": age,
        "tinggi_cm": height,
        "posisi_pengukuran": str(posisi).strip().lower(),
        "tinggi_terkoreksi_cm": round(corrected, 4),
        "zscore_tb_u": round(float(result.z_score_estimate), 4),
        "status_pb_tb_u": result.category,
        "reference_key": index,
        "z_is_estimate": True,
    }


def score_tb_u_by_age(usia_bulan: Any, jenis_kelamin: Any, tinggi_cm: Any,
                      posisi: Any) -> dict[str, Any]:
    """Score TB/U from an age in months, for callers that already know the age."""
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

    corrected, _ = normalize_measurement(age, height, engine_position)
    index = "pb_u" if age <= 24 else "tb_u"
    result = refs().result_age(index, age, sex, corrected)
    return {
        "usia_bulan": age,
        "tinggi_cm": height,
        "posisi_pengukuran": str(posisi).strip().lower(),
        "tinggi_terkoreksi_cm": round(corrected, 4),
        "zscore_tb_u": round(float(result.z_score_estimate), 4),
        "status_pb_tb_u": result.category,
        "reference_key": index,
    }


def growth_rate(z_previous: float, z_current: float, delta_months: float) -> float:
    """(Z_latest - Z_previous) / delta_months, in SD/month."""
    if delta_months is None or delta_months <= 0:
        raise GrowthDataError("delta_months harus lebih besar dari nol.")
    return (float(z_current) - float(z_previous)) / float(delta_months)


def estimate_time_to_target(z_current: float, rate: float | None,
                            has_enough_history: bool) -> dict[str, Any]:
    """Turn an observed Z-score and rate into a status plus an estimate.

    Never invents a rate, never divides by zero, never reports a positive
    recovery time when the child is moving away from the target.
    """
    if not has_enough_history:
        return _result(z_current, None, None, INSUFFICIENT_DATA,
                       "Riwayat pengukuran belum cukup untuk menghitung laju pertumbuhan.")

    if z_current >= Z_TARGET:
        return _result(z_current, None, 0.0, TARGET_REACHED,
                       "Z-score TB/U sudah mencapai batas normal (-2 SD).")

    if rate is None:
        return _result(z_current, None, None, INSUFFICIENT_DATA,
                       "Laju pertumbuhan tidak dapat dihitung dari data yang ada.")

    if rate > 0:
        months = (Z_TARGET - z_current) / rate
        return _result(z_current, rate, round(months, 1), ESTIMATED,
                       "Estimasi dari laju perubahan Z-score yang teramati, bukan kepastian klinis.")

    if rate == 0:
        return _result(z_current, rate, None, NO_POSITIVE_GROWTH,
                       "Laju perubahan Z-score nol; tidak ada pembagian dan tidak ada estimasi.")

    return _result(z_current, rate, None, DECLINING,
                   "Z-score menurun; estimasi waktu menuju target tidak dihasilkan.")


def _result(z_current, rate, months, status, reason) -> dict[str, Any]:
    return {
        "z_current": round(float(z_current), 2),
        "z_target": Z_TARGET,
        "growth_rate": None if rate is None else round(float(rate), 4),
        "growth_rate_unit": "SD/month",
        "estimated_months": months,
        "status": status,
        "reason": reason,
    }


def _valid_points(measurements: Iterable[Any]) -> list[Any]:
    """Measurements with a real Z-score and date, sorted chronologically."""
    points = [
        m for m in measurements
        if getattr(m, "zscore_tb_u", None) is not None and getattr(m, "tanggal_ukur", None) is not None
    ]
    points.sort(key=lambda m: m.tanggal_ukur)
    return points


def summarize(measurements: Iterable[Any]) -> dict[str, Any]:
    """Full growth-monitoring payload for one child's measurements.

    Method for more than two measurements: the rate uses the two most recent
    *consecutive valid* measurements, so a single unusual older value cannot
    dominate. Every earlier point stays visible in ``riwayat``.
    """
    points = _valid_points(measurements)
    if not points:
        payload = estimate_time_to_target(0.0, None, False)
        payload["z_current"] = None
        payload["riwayat"] = []
        payload["method"] = "Tidak ada pengukuran dengan Z-score TB/U."
        return payload

    current = points[-1]
    z_current = float(current.zscore_tb_u)
    history = [history_row(m) for m in points]

    rate = None
    delta_months = None
    previous = None
    if len(points) >= 2:
        previous = points[-2]
        gap_days = (current.tanggal_ukur - previous.tanggal_ukur).days
        if gap_days > 0:
            delta_months = round(gap_days / DAYS_PER_MONTH, 4)
            rate = growth_rate(previous.zscore_tb_u, z_current, delta_months)

    payload = estimate_time_to_target(z_current, rate, has_enough_history=len(points) >= 2)
    payload.update({
        "z_previous": None if previous is None else round(float(previous.zscore_tb_u), 2),
        "delta_months": delta_months,
        "previous_measurement_date": None if previous is None else previous.tanggal_ukur.date().isoformat(),
        "current_measurement_date": current.tanggal_ukur.date().isoformat(),
        "measurement_count": len(points),
        "riwayat": history,
        "method": (
            "Laju dihitung dari dua pengukuran valid terakhir: "
            "(Z_terbaru - Z_sebelumnya) / selisih bulan. "
            "Estimasi = (z_target - z_current) / laju. "
            "Z-score berasal dari mesin aturan Permenkes."
        ),
    })
    return payload


def history_row(m: Any) -> dict[str, Any]:
    return {
        "measurement_id": m.id,
        "child_id": m.anak_id,
        "measurement_date": m.tanggal_ukur.date().isoformat(),
        "age_in_months": m.usia_bulan,
        "height_cm": m.tinggi_badan,
        "height_measurement_position": m.posisi_pengukuran,
        "tinggi_terkoreksi_cm": m.tinggi_terkoreksi_cm,
        "zscore_tb_u": None if m.zscore_tb_u is None else round(float(m.zscore_tb_u), 2),
        "status_pb_tb_u": m.status_pb_tb_u,
    }
