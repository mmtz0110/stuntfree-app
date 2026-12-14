import unittest

from app.services.growth_validation import (
    validate_measurement_age_and_gender,
    validate_measurement_values,
)


class GrowthValidationTests(unittest.TestCase):
    def test_accepts_supported_age_and_gender_boundaries(self):
        self.assertIsNone(validate_measurement_age_and_gender(0, 0))
        self.assertIsNone(validate_measurement_age_and_gender(59, 1))

    def test_accepts_plausible_measurement_values(self):
        self.assertIsNone(validate_measurement_values(24, 12.5, 87.0, 1))

    def test_rejects_unrealistic_weight_and_height(self):
        with self.assertRaisesRegex(ValueError, "Berat badan"):
            validate_measurement_values(24, -1.0, 87.0, 1)
        with self.assertRaisesRegex(ValueError, "Tinggi badan"):
            validate_measurement_values(24, 12.5, 500.0, 1)

    def test_reports_actual_age_when_child_is_outside_under_five_range(self):
        with self.assertRaisesRegex(ValueError, "60 bulan.*0-59 bulan"):
            validate_measurement_age_and_gender(60, 1)

    def test_reports_unsupported_gender_separately(self):
        with self.assertRaisesRegex(ValueError, "jenis kelamin.*0 atau 1"):
            validate_measurement_age_and_gender(24, 2)


if __name__ == "__main__":
    unittest.main()