from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import math


CENT = Decimal("0.01")
CHART_LEFT = 48
CHART_RIGHT = 620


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
        x = (
            (CHART_LEFT + CHART_RIGHT) / 2
            if len(rows) == 1
            else CHART_LEFT + index * (CHART_RIGHT - CHART_LEFT) / (len(rows) - 1)
        )
        y = y_bottom - (row[field] - lower) / (upper - lower) * (y_bottom - y_top)
        points.append({
            "x": round(x, 1),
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


def build_growth_chart(logs):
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
    }
