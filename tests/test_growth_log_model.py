import unittest
from unittest.mock import Mock, patch

from app.models.growth_model import GrowthModel


class GrowthLogModelTests(unittest.TestCase):
    def test_update_log_targets_the_requested_row(self):
        data = {
            "tanggal_ukur": "2026-12-15",
            "usia_bulan": 24,
            "berat_badan": 12.35,
            "tinggi_badan": 88.0,
            "status_stunting": "Normal",
        }
        fake_appwrite = Mock()
        fake_appwrite.db_id = "database"

        with patch("app.models.growth_model.appwrite", fake_appwrite):
            GrowthModel.update_log("log-id", data)

        fake_appwrite.db.update_row.assert_called_once_with(
            database_id="database",
            table_id=GrowthModel.TABLE_ID,
            row_id="log-id",
            data=data,
        )

    def test_delete_log_targets_the_requested_row(self):
        fake_appwrite = Mock()
        fake_appwrite.db_id = "database"

        with patch("app.models.growth_model.appwrite", fake_appwrite):
            GrowthModel.delete_log("log-id")

        fake_appwrite.db.delete_row.assert_called_once_with(
            database_id="database",
            table_id=GrowthModel.TABLE_ID,
            row_id="log-id",
        )


if __name__ == "__main__":
    unittest.main()