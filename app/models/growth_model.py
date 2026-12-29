from appwrite.id import ID
from appwrite.exception import AppwriteException
from appwrite.query import Query

from app.services.appwrite_service import appwrite


class GrowthModel:
    TABLE_ID = "growth_logs"

    @staticmethod
    def _position_column_missing(exc):
        error_type = str(getattr(exc, "type", "")).lower()
        details = " ".join(
            str(value)
            for value in (
                getattr(exc, "message", ""),
                getattr(exc, "response", ""),
            )
        ).lower()
        mentions_position = "posisi_pengukuran" in details
        describes_missing_column = any(
            phrase in details
            for phrase in ("unknown attribute", "attribute not found", "unknown column")
        ) or error_type in {"attribute_not_found", "unknown_attribute", "unknown_column"}
        return mentions_position and describes_missing_column

    @classmethod
    def add_log(
        cls, anak_id, tanggal_ukur, usia_bulan, berat_badan, tinggi_badan,
        status_stunting, prediksi_durasi, posisi_pengukuran=None
    ):
        data = {
            "anak_id": anak_id,
            "tanggal_ukur": tanggal_ukur,
            "usia_bulan": int(usia_bulan),
            "berat_badan": float(berat_badan),
            "tinggi_badan": float(tinggi_badan),
            "status_stunting": status_stunting,
        }
        if posisi_pengukuran:
            data["posisi_pengukuran"] = posisi_pengukuran
        if prediksi_durasi is not None:
            data["prediksi_durasi"] = float(prediksi_durasi)
        try:
            return appwrite.db.create_row(
                database_id=appwrite.db_id,
                table_id=cls.TABLE_ID,
                row_id=ID.unique(),
                data=data,
            )
        except AppwriteException as exc:
            if "posisi_pengukuran" not in data or not cls._position_column_missing(exc):
                raise
            # Older Appwrite schemas may not yet have this optional column.
            data.pop("posisi_pengukuran")
            return appwrite.db.create_row(
                database_id=appwrite.db_id,
                table_id=cls.TABLE_ID,
                row_id=ID.unique(),
                data=data,
            )

    @classmethod
    def get_by_child(cls, anak_id):
        return appwrite.list_all_rows(
            database_id=appwrite.db_id,
            table_id=cls.TABLE_ID,
            queries=[
                Query.equal("anak_id", anak_id),
                Query.order_desc("tanggal_ukur"),
            ],
        )

    @classmethod
    def get_by_children(cls, anak_ids):
        """Fetch logs for several children in one Appwrite query, then group locally."""
        child_ids = list(dict.fromkeys(anak_ids or []))
        if not child_ids:
            return {}
        result = appwrite.list_all_rows(
            database_id=appwrite.db_id,
            table_id=cls.TABLE_ID,
            queries=[
                Query.equal("anak_id", child_ids),
                Query.order_desc("tanggal_ukur"),
            ],
        )
        grouped = {child_id: [] for child_id in child_ids}
        for row in result.rows:
            child_id = row.data.get("anak_id")
            if child_id in grouped:
                grouped[child_id].append(row)
        return grouped

    @classmethod
    def update_log(cls, row_id, data):
        try:
            return appwrite.db.update_row(
                database_id=appwrite.db_id,
                table_id=cls.TABLE_ID,
                row_id=row_id,
                data=data,
            )
        except AppwriteException as exc:
            if "posisi_pengukuran" not in data or not cls._position_column_missing(exc):
                raise
            compatible_data = {key: value for key, value in data.items() if key != "posisi_pengukuran"}
            return appwrite.db.update_row(
                database_id=appwrite.db_id,
                table_id=cls.TABLE_ID,
                row_id=row_id,
                data=compatible_data,
            )

    @classmethod
    def delete_log(cls, row_id):
        return appwrite.db.delete_row(
            database_id=appwrite.db_id,
            table_id=cls.TABLE_ID,
            row_id=row_id,
        )
