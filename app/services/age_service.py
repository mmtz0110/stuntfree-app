from datetime import date


def age_in_months(birth_date: str, as_of: date) -> int:
    born = date.fromisoformat(str(birth_date)[:10])
    months = (as_of.year - born.year) * 12 + as_of.month - born.month
    if as_of.day < born.day:
        months -= 1
    return months