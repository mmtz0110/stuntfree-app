import unittest
from unittest.mock import patch

import app.services.gemma_service as gemma_module


class GemmaAdaptivePromptTests(unittest.TestCase):
    def test_adaptive_recommendation_sends_latest_measurement_to_gemma(self):
        calls = []

        class FakeGemmaService:
            def generate_rekomendasi(self, *args, **kwargs):
                calls.append((args, kwargs))
                return {"degraded": False, "teks": "Pantau pertumbuhan."}

        with patch.object(gemma_module, "gemma_service", FakeGemmaService(), create=True):
            recommendation = gemma_module.generate_adaptive_recommendation(
                "Pendek", 30, 10.2, 84.0, 1
            )

        self.assertEqual(recommendation, "Pantau pertumbuhan.")
        self.assertEqual(
            calls,
            [
                (
                    (),
                    {
                        "official_category": "Pendek",
                        "usia_bulan": 30,
                        "tinggi_cm": 84.0,
                        "jenis_kelamin": 1,
                        "berat_kg": 10.2,
                    },
                )
            ],
        )
if __name__ == "__main__":
    unittest.main()
