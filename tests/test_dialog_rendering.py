import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app import create_app
from app.models.user_model import AuthenticatedUser


class DialogRenderingTests(unittest.TestCase):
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

    def test_dashboard_has_add_child_dialog_and_no_add_child_nav_link(self):
        with patch(
            "app.blueprints.dashboard.routes.ChildModel.get_by_user",
            return_value=SimpleNamespace(rows=[]),
        ):
            response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'data-dialog-open="child-create-dialog"', response.data)
        self.assertIn(b'<dialog class="app-dialog" id="child-create-dialog"', response.data)
        self.assertNotIn(b">Tambah anak</a>", response.data)

    def test_children_page_has_same_add_child_dialog(self):
        with patch(
            "app.blueprints.children.routes.ChildModel.get_by_user",
            return_value=SimpleNamespace(rows=[]),
        ):
            response = self.client.get("/children/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'data-dialog-open="child-create-dialog"', response.data)
        self.assertIn(b'name="tanggal_lahir" type="date"', response.data)


if __name__ == "__main__":
    unittest.main()
