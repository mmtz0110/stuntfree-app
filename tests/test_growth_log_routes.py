import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app import create_app
from app.models.user_model import AuthenticatedUser


class GrowthLogRouteTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.client = self.app.test_client()
        self.user_loader = patch(
            "app.models.user_model.UserModel.get_login_user",
            return_value=AuthenticatedUser("parent-1", "Parent", "orang_tua"),
        )
        self.user_loader.start()
        self.addCleanup(self.user_loader.stop)
        with self.client.session_transaction() as session:
            session["_user_id"] = "parent-1"
            session["_fresh"] = True
            session["_csrf_token"] = "test-csrf"

    def _child(self, owner="parent-1"):
        return SimpleNamespace(
            id="child-1",
            data={
                "user_id": owner,
                "tanggal_lahir": "2024-01-01",
                "jenis_kelamin": 0,
            },
        )

    def _log(self):
        return SimpleNamespace(
            id="log-1",
            data={
                "anak_id": "child-1",
                "tanggal_ukur": "2025-12-01T10:00:00",
                "usia_bulan": 23,
                "berat_badan": 11.0,
                "tinggi_badan": 84.0,
                "status_stunting": "Pendek",
            },
        )

    def test_edit_reclassifies_log_and_updates_matching_recommendation(self):
        log = self._log()
        old_recommendation = SimpleNamespace(
            id="recommendation-1",
            data={"tanggal": log.data["tanggal_ukur"]},
        )

        with (
            patch("app.blueprints.children.routes.ChildModel.get_by_id", return_value=self._child()),
            patch("app.blueprints.children.routes.GrowthModel.get_by_child", return_value=SimpleNamespace(rows=[log])),
            patch("app.blueprints.children.routes.classify_all", return_value={"indikator": {"pb_tb_u": {"category": "Normal"}}}) as classify,
            patch("app.blueprints.children.routes.generate_adaptive_recommendation", return_value="Saran baru"),
            patch("app.blueprints.children.routes.GrowthModel.update_log") as update_log,
            patch("app.blueprints.children.routes.RecommendationModel.get_by_child", return_value=SimpleNamespace(rows=[old_recommendation])),
            patch("app.blueprints.children.routes.RecommendationModel.update") as update_recommendation,
        ):
            response = self.client.post(
                "/children/child-1/growth/log-1/edit",
                data={
                    "csrf_token": "test-csrf",
                    "tanggal_ukur": "2026-01-01",
                    "berat_badan": "12.345",
                    "tinggi_badan": "88",
                    "posisi_pengukuran": "berdiri",
                },
            )

        self.assertEqual(response.status_code, 302)
        classify.assert_called_once_with(24, 0, 88.0, "berdiri", berat_kg=12.35)
        update_log.assert_called_once_with(
            "log-1",
            {
                "tanggal_ukur": "2026-01-01",
                "usia_bulan": 24,
                "berat_badan": 12.35,
                "tinggi_badan": 88.0,
                "status_stunting": "Normal",
            },
        )
        update_recommendation.assert_called_once()

    def test_create_saves_weight_rounded_to_two_decimal_places(self):
        with (
            patch("app.blueprints.children.routes.ChildModel.get_by_id", return_value=self._child()),
            patch("app.blueprints.children.routes.age_in_months", return_value=24),
            patch("app.blueprints.children.routes.classify_all", return_value={"indikator": {"pb_tb_u": {"category": "Normal"}}}),
            patch("app.blueprints.children.routes.generate_adaptive_recommendation", return_value="Saran"),
            patch("app.blueprints.children.routes.GrowthModel.add_log") as add_log,
            patch("app.blueprints.children.routes.RecommendationModel.create"),
        ):
            response = self.client.post(
                "/children/child-1/growth",
                data={
                    "csrf_token": "test-csrf",
                    "berat_badan": "12.345",
                    "tinggi_badan": "88",
                    "posisi_pengukuran": "berdiri",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(add_log.call_args.kwargs["berat_badan"], 12.35)

    def test_delete_removes_log_and_its_timestamp_matched_recommendation(self):
        log = self._log()
        recommendation = SimpleNamespace(
            id="recommendation-1",
            data={"tanggal": log.data["tanggal_ukur"]},
        )

        with (
            patch("app.blueprints.children.routes.ChildModel.get_by_id", return_value=self._child()),
            patch("app.blueprints.children.routes.GrowthModel.get_by_child", return_value=SimpleNamespace(rows=[log])),
            patch("app.blueprints.children.routes.GrowthModel.delete_log") as delete_log,
            patch("app.blueprints.children.routes.RecommendationModel.get_by_child", return_value=SimpleNamespace(rows=[recommendation])),
            patch("app.blueprints.children.routes.RecommendationModel.delete") as delete_recommendation,
        ):
            response = self.client.post(
                "/children/child-1/growth/log-1/delete",
                data={"csrf_token": "test-csrf"},
            )

        self.assertEqual(response.status_code, 302)
        delete_log.assert_called_once_with("log-1")
        delete_recommendation.assert_called_once_with("recommendation-1")

    def test_owner_cannot_edit_another_parents_child(self):
        with (
            patch("app.blueprints.children.routes.ChildModel.get_by_id", return_value=self._child("other-parent")),
            patch("app.blueprints.children.routes.GrowthModel.update_log") as update_log,
        ):
            response = self.client.post(
                "/children/child-1/growth/log-1/edit",
                data={"csrf_token": "test-csrf"},
            )

        self.assertEqual(response.status_code, 302)
        update_log.assert_not_called()

    def test_growth_page_renders_shared_chart_and_log_actions(self):
        first_log = self._log()
        second_log = SimpleNamespace(
            id="log-2",
            data={
                "anak_id": "child-1",
                "tanggal_ukur": "2025-11-01T10:00:00",
                "usia_bulan": 22,
                "berat_badan": 10.5,
                "tinggi_badan": 82.0,
                "status_stunting": "Pendek",
            },
        )

        with (
            patch("app.blueprints.children.routes.ChildModel.get_by_id", return_value=self._child()),
            patch("app.blueprints.children.routes.GrowthModel.get_by_child", return_value=SimpleNamespace(rows=[first_log, second_log])),
            patch("app.blueprints.children.routes.RecommendationModel.get_by_child", return_value=SimpleNamespace(rows=[])),
        ):
            response = self.client.get("/children/child-1/growth")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'data-dialog-open="growth-form-dialog"', response.data)
        self.assertIn(b'<dialog class="app-dialog" id="growth-form-dialog"', response.data)
        self.assertIn(b"chart-line chart-height", response.data)
        self.assertIn(b"chart-line chart-weight", response.data)
        self.assertIn(b'step="0.01"', response.data)
        self.assertIn(b"Simpan perubahan", response.data)
        self.assertIn(b"Hapus", response.data)


if __name__ == "__main__":
    unittest.main()
