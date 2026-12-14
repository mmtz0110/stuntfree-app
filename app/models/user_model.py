from flask_login import UserMixin

from app.services.appwrite_service import appwrite


class AuthenticatedUser(UserMixin):
    def __init__(self, user_id: str, name: str, role: str):
        self.id = user_id
        self.name = name
        self.role = role


class UserModel:
    TABLE_ID = "users"

    @classmethod
    def create_profile(
        cls, user_id: str, nama_orang_tua: str, email: str,
        nomor_telepon: str, role: str
    ):
        return appwrite.db.create_row(
            database_id=appwrite.db_id,
            table_id=cls.TABLE_ID,
            row_id=user_id,
            data={
                "nama_orang_tua": nama_orang_tua,
                "email": email,
                "nomor_telepon": nomor_telepon,
                "role": role,
            },
        )

    @classmethod
    def get_by_id(cls, user_id: str):
        try:
            return appwrite.db.get_row(
                database_id=appwrite.db_id,
                table_id=cls.TABLE_ID,
                row_id=user_id,
            )
        except Exception:
            return None

    @classmethod
    def get_login_user(cls, user_id: str):
        profile = cls.get_by_id(user_id)
        profile_data = (
            profile.data
            if profile and isinstance(profile.data, dict)
            else {}
        )
        return AuthenticatedUser(
            user_id,
            profile_data.get("nama_orang_tua", "Pengguna"),
            profile_data.get("role", "orang_tua"),
        )
