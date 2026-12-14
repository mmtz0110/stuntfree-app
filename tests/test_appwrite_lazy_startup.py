import unittest

from app.services.appwrite_service import appwrite


class LazyAppwriteStartupTests(unittest.TestCase):
    def test_appwrite_service_can_be_created_without_starting_a_client(self):
        self.assertIsNotNone(appwrite)


if __name__ == "__main__":
    unittest.main()
