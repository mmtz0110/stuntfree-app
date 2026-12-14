import unittest

from app.services.ml_service import MLService


class MLServiceTests(unittest.TestCase):
    def test_normal_measurement_returns_normal_status(self):
        status, duration = MLService.predict_stunting(24, 12.5, 87.0, 1)
        self.assertEqual(status, "Normal")
        self.assertEqual(duration, 0.0)

    def test_severely_short_measurement_returns_severe_status(self):
        status, duration = MLService.predict_stunting(24, 10.0, 60.0, 0)
        self.assertEqual(status, "Sangat Pendek (Severely Stunted)")
        self.assertGreater(duration, 0.0)

    def test_weight_is_considered(self):
        status, _ = MLService.predict_stunting(24, 2.0, 87.0, 1)
        self.assertNotEqual(status, "Normal")


if __name__ == "__main__":
    unittest.main()
