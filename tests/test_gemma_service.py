import unittest

from app.services.gemma_service import build_adaptive_prompt, _fallback_recommendation


class GemmaAdaptivePromptTests(unittest.TestCase):
    def test_normal_status_prompt_emphasizes_maintenance(self):
        prompt = build_adaptive_prompt("Normal", 24, 12.5, 88.0, 1, 0.0)
        self.assertIn("pertahankan", prompt.lower())
        self.assertIn("24 bulan", prompt)

    def test_stunting_status_prompt_emphasizes_medical_referral(self):
        prompt = build_adaptive_prompt(
            "Sangat Pendek (Severely Stunted)", 18, 8.4, 74.0, 0, 6.0
        )
        self.assertIn("segera", prompt.lower())
        self.assertIn("dokter", prompt.lower())
        self.assertIn("6 bulan", prompt)

    def test_fallback_normal_status_is_safe_and_positive(self):
        recommendation = _fallback_recommendation("Normal", 0.0)
        self.assertIn("Pertahankan", recommendation)

    def test_risk_status_prompt_emphasizes_prevention(self):
        prompt = build_adaptive_prompt("Pendek (Stunted)", 30, 10.2, 84.0, 1, 3.5)
        self.assertIn("pencegahan", prompt.lower())
        self.assertIn("3.5 bulan", prompt)


if __name__ == "__main__":
    unittest.main()
