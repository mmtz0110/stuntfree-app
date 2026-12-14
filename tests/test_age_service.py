import unittest
from datetime import date

from app.services.age_service import age_in_months


class AgeInMonthsTests(unittest.TestCase):
    def test_age_increments_on_monthly_birthday(self):
        self.assertEqual(age_in_months("2025-01-15", date(2025, 2, 14)), 0)
        self.assertEqual(age_in_months("2025-01-15", date(2025, 2, 15)), 1)

    def test_age_counts_years_as_months(self):
        self.assertEqual(age_in_months("2024-12-31", date(2025, 12, 30)), 11)
        self.assertEqual(age_in_months("2024-12-31", date(2025, 12, 31)), 12)


if __name__ == "__main__":
    unittest.main()