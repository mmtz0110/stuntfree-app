from appwrite.id import ID
from appwrite.query import Query

from app.services.appwrite_service import appwrite


class RecommendationModel:
    TABLE_ID = "ai_recommendations"

    @classmethod
    def get_by_child(cls, anak_id):
        return appwrite.list_all_rows(
            database_id=appwrite.db_id,
            table_id=cls.TABLE_ID,
            queries=[
                Query.equal("anak_id", anak_id),
                Query.order_desc("tanggal"),
            ],
        )

    @classmethod
    def create(cls, anak_id, tanggal, kategori, nama_rekomendasi):
        return appwrite.db.create_row(
            database_id=appwrite.db_id,
            table_id=cls.TABLE_ID,
            row_id=ID.unique(),
            data={
                "anak_id": anak_id,
                "tanggal": tanggal,
                "kategori": kategori,
                "nama_rekomendasi": nama_rekomendasi,
                "is_checked": False,
            },
        )

    @classmethod
    def update(cls, row_id, tanggal, kategori, nama_rekomendasi):
        return appwrite.db.update_row(
            database_id=appwrite.db_id,
            table_id=cls.TABLE_ID,
            row_id=row_id,
            data={
                "tanggal": tanggal,
                "kategori": kategori,
                "nama_rekomendasi": nama_rekomendasi,
            },
        )

    @classmethod
    def delete(cls, row_id):
        return appwrite.db.delete_row(
            database_id=appwrite.db_id,
            table_id=cls.TABLE_ID,
            row_id=row_id,
        )
