import logging
from types import SimpleNamespace

from appwrite.client import Client
from appwrite.exception import AppwriteException
from appwrite.query import Query
from appwrite.services.account import Account
from appwrite.services.tables_db import TablesDB
from appwrite.services.users import Users

from app.config import Config

logger = logging.getLogger(__name__)


class AppwriteService:
    def __init__(self) -> None:
        self.db_id = Config.APPWRITE_DATABASE_ID
        self._client = None
        self._db = None
        self._users = None
        self._account = None

    def _require_project(self) -> None:
        if not Config.APPWRITE_PROJECT_ID:
            raise RuntimeError("APPWRITE_PROJECT_ID belum dikonfigurasi")

    def _require_credentials(self) -> None:
        self._require_project()
        if not Config.APPWRITE_API_KEY:
            raise RuntimeError("APPWRITE_API_KEY belum dikonfigurasi")

    def _get_client(self):
        self._require_credentials()
        if self._client is None:
            self._client = (
                Client()
                .set_endpoint(Config.APPWRITE_ENDPOINT)
                .set_project(Config.APPWRITE_PROJECT_ID)
                .set_key(Config.APPWRITE_API_KEY)
            )
        return self._client

    @property
    def client(self):
        return self._get_client()

    @property
    def db(self):
        if self._db is None:
            self._db = TablesDB(self._get_client())
        return self._db

    @property
    def users(self):
        if self._users is None:
            self._users = Users(self._get_client())
        return self._users

    @property
    def account(self):
        if self._account is None:
            self._require_project()
            account_client = (
                Client()
                .set_endpoint(Config.APPWRITE_ENDPOINT)
                .set_project(Config.APPWRITE_PROJECT_ID)
            )
            self._account = Account(account_client)
        return self._account

    def list_all_rows(self, database_id: str, table_id: str, queries=None):
        """Fetch every matching row across Appwrite pagination pages."""
        base_queries = list(queries or [])
        rows = []
        offset = 0
        page_size = 100
        while True:
            page = self.db.list_rows(
                database_id=database_id,
                table_id=table_id,
                queries=base_queries
                + [Query.limit(page_size), Query.offset(offset)],
            )
            page_rows = page.rows or []
            rows.extend(page_rows)
            offset += len(page_rows)
            if not page_rows or offset >= getattr(page, "total", offset):
                break
        return SimpleNamespace(rows=rows, total=len(rows))

    def ping(self) -> bool:
        """Check connectivity with Appwrite once when the service is initialized."""
        try:
            self.client.call(
                "get",
                "/health",
                headers={"content-type": ""},
            )
        except (AppwriteException, RuntimeError) as exc:
            logger.error("Appwrite ping failed: %s", exc)
            return False
        logger.info(
            "Appwrite ping succeeded for project %s",
            Config.APPWRITE_PROJECT_NAME,
        )
        return True


appwrite = AppwriteService()
