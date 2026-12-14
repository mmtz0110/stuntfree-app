import unittest

from app import create_app


class AppSecurityTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, WTF_CSRF_ENABLED=True)
        self.client = self.app.test_client()

    def test_health_endpoint_is_public(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "online")

    def test_post_without_csrf_token_is_rejected(self):
        response = self.client.post(
            "/auth/login", data={"email": "a@example.com", "password": "x"}
        )
        self.assertEqual(response.status_code, 400)

    def test_logout_uses_post_only(self):
        self.assertEqual(self.client.get("/auth/logout").status_code, 405)

    def test_login_page_renders_csrf_token(self):
        response = self.client.get("/auth/login")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'name="csrf_token"', response.data)


if __name__ == "__main__":
    unittest.main()
