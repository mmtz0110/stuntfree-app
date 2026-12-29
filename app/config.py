import logging
import os
import secrets

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

_secret_key = os.getenv("FLASK_SECRET_KEY")
if not _secret_key:
    logger.warning(
        "FLASK_SECRET_KEY belum diatur; memakai kunci acak sementara. "
        "Sesi akan hilang setiap restart."
    )
    _secret_key = secrets.token_hex(32)


class Config:
    SECRET_KEY = _secret_key
    APPWRITE_ENDPOINT = os.getenv(
        "APPWRITE_ENDPOINT", "https://sgp.cloud.appwrite.io/v1"
    )
    APPWRITE_PROJECT_ID = os.getenv(
        "APPWRITE_PROJECT_ID", "6ae9e817000285cf5045"
    )
    APPWRITE_PROJECT_NAME = os.getenv("APPWRITE_PROJECT_NAME", "Stuntfree")
    APPWRITE_API_KEY = os.getenv("APPWRITE_API_KEY")
    APPWRITE_DATABASE_ID = os.getenv("APPWRITE_DATABASE_ID", "stuntfree_db")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    GEMMA_MODEL = os.getenv("GEMMA_MODEL") or os.getenv("GEMINI_MODEL") or "gemma-4-26b-a4b-it"
    VERCEL_ANALYTICS_ENABLED = os.getenv("VERCEL_ANALYTICS_ENABLED", "false").lower() in {
        "1", "true", "yes", "on"
    }
