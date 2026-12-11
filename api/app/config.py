"""Configuración desde variables de entorno (api/.env si existe)."""
import os
from pathlib import Path

from dotenv import load_dotenv

API_DIR = Path(__file__).resolve().parent.parent
load_dotenv(API_DIR / ".env")


def _resolve_sqlite_url(url: str) -> str:
    """Las rutas SQLite relativas se resuelven contra api/, no contra el cwd."""
    prefix = "sqlite:///"
    if url.startswith(prefix) and not url.startswith("sqlite:////"):
        path = url[len(prefix):]
        if path and path != ":memory:" and not os.path.isabs(path):
            return prefix + str((API_DIR / path).resolve())
    return url


DATABASE_URL = _resolve_sqlite_url(os.getenv("DATABASE_URL", "sqlite:///../yiwu_dev.db"))
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production-32chars")
IMAGE_SERVER_URL = os.getenv("IMAGE_SERVER_URL", "https://images.flyon-yiwu-market.com").rstrip("/")
REFS_DB_PATH = os.getenv("REFS_DB_PATH", "/var/flyon_refs/referencias.db")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
