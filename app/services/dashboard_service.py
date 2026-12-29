from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import math
from types import SimpleNamespace


CENT = Decimal("0.01")


def format_measurement_date(value) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if not isinstance(value, str) or not value.strip():
        return "-"
    return value.strip()[:10]


def format_measurement_value(value) -> str:
    try:
        number = Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        return "-"
    if not number.is_finite():
        return "-"
    return format(number.normalize(), "f")


def _measurement_data(log):
    if isinstance(log, dict):
        return log.get("data", log)
    return getattr(log, "data", {}) or {}


def _finite_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _metric_series(rows, field, y_top, y_bottom):
    values = [
        (index, row)
        for index, row in enumerate(rows)
        if row[field] is not None
    ]
    if not values:
        return {"points": [], "polyline": "", "values": [], "scale_top": "", "scale_bottom": ""}

    measurements = [row[field] for _, row in values]
    minimum = min(measurements)
    maximum = max(measurements)
    span = maximum - minimum
    padding = span * 0.1 if span else max(abs(minimum) * 0.05, 0.5)
    lower = minimum - padding
    upper = maximum + padding
    points = []
    for index, row in values:
        # Use the same percentage scale for the SVG lines, markers and date ticks.
        x = 50 if len(rows) == 1 else 100 * index / (len(rows) - 1)
        y = y_bottom - (row[field] - lower) / (upper - lower) * (y_bottom - y_top)
        points.append({
            "x": round(x, 3),
            "y": round(y, 1),
            "value": format_measurement_value(row[field]),
            "date": row["date"],
        })
    return {
        "points": points,
        "polyline": " ".join(f"{point['x']},{point['y']}" for point in points),
        "values": measurements,
        "scale_top": format_measurement_value(upper),
        "scale_bottom": format_measurement_value(lower),
    }


def growth_reference(logs, sex):
    """Show both scenarios when the measurement position was not recorded."""
    from ml_handoff.services.growth_service import refs, sex_name
    from ml_handoff.services.rule_engine_service import classify_all

    if not logs or sex is None:
        return None
    row = _measurement_data(logs[0])
    age = row.get("usia_bulan")
    if type(age) is not int or not 0 <= age <= 60:
        return None
    position = row.get("posisi_pengukuran")
    options = []
    try:
        for mode in ([position] if position else ["telentang", "berdiri"]):
            result = classify_all(age, sex, row.get("tinggi_badan"), mode)
            indicator = result["indikator"]["pb_tb_u"]
            score = indicator["z_score_estimate"]
            options.append(dict(mode=mode, score=score, adjusted=result["tinggi_terkoreksi_cm"],
                                outside=indicator["extrapolated"],
                                percent=round((max(-3, min(3, score)) + 3) * 100 / 6, 2)))
        key = "pb_u" if age <= 24 else "tb_u"
        cutoffs = refs().standards[key][sex_name(sex)][str(age)]
        cutoff, median = cutoffs[1], cutoffs[3]
        for option in options:
            # Compare unrounded measurements, just like the classification engine.
            delta = option["adjusted"] - cutoff
            option["direction"] = "di bawah" if delta < 0 else "di atas" if delta > 0 else "tepat"
            option["gap"] = round(abs(option["score"] + 2), 2)
    except (ValueError, KeyError, TypeError):
        return None
    return dict(age=age, median=median, cutoff=cutoff, options=options, height=row["tinggi_badan"])


def build_growth_chart(logs, sex=None):
    rows = []
    for log in logs:
        data = _measurement_data(log)
        raw_date = data.get("tanggal_ukur")
        label = format_measurement_date(raw_date)
        if label == "-":
            continue
        rows.append({
            "date": label,
            "sort_date": str(raw_date),
            "height": _finite_number(data.get("tinggi_badan")),
            "weight": _finite_number(data.get("berat_badan")),
        })
    rows.sort(key=lambda row: row["sort_date"])
    return {
        "height": _metric_series(rows, "height", 28, 94),
        "weight": _metric_series(rows, "weight", 132, 198),
        "labels": [row["date"] for row in rows],
        "reference": growth_reference(logs, sex),
    }


def build_recovery_estimate(logs, sex=None):
    """Estimate time to the -2 SD boundary from valid recorded measurements."""
    from ml_handoff.services.growth_service import score_tb_u_by_age, summarize

    measurements = []
    for log in logs:
        data = _measurement_data(log)
        if not data.get("posisi_pengukuran") or sex is None:
            continue
        try:
            scored = score_tb_u_by_age(
                data.get("usia_bulan"), sex, data.get("tinggi_badan"),
                data.get("posisi_pengukuran"),
            )
            measured_at = datetime.fromisoformat(str(data.get("tanggal_ukur"))[:10])
        except (TypeError, ValueError, KeyError):
            continue
        measurements.append(SimpleNamespace(
            zscore_tb_u=scored["zscore_tb_u"],
            tanggal_ukur=measured_at,
        ))
    return summarize(measurements)
