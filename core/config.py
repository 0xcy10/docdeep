from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import unquote

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _resolve_database_uri() -> str:
    raw = os.getenv("DATABASE_URL")
    if not raw:
        return f"sqlite:///{BASE_DIR / 'instance' / 'docdeep.db'}"
    if raw.startswith("sqlite:///") and not raw.startswith("sqlite:////"):
        relative = raw.replace("sqlite:///", "", 1)
        absolute = (BASE_DIR / unquote(relative)).resolve()
        return f"sqlite:///{absolute}"
    return raw


class AppConfig:
    """Central application configuration shared by all interfaces."""

    SECRET_KEY = os.getenv("SECRET_KEY", "docdeep-dev-key-change-me")
    SQLALCHEMY_DATABASE_URI = _resolve_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "instance" / "uploads"))
    TEMP_WORKSPACE_FOLDER = os.getenv(
        "TEMP_WORKSPACE_FOLDER", str(BASE_DIR / "instance" / "workspace")
    )
    LOG_FILE = os.getenv("LOG_FILE", str(BASE_DIR / "instance" / "docdeep.log"))
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", str(50 * 1024 * 1024)))
    ALLOWED_EXTENSIONS = {"pdf", "doc", "docx", "xls", "xlsx", "rtf"}

    YARA_RULES_PATH = os.getenv("YARA_RULES_PATH", str(BASE_DIR / "rules" / "yara"))
    ENABLE_TIKA = os.getenv("ENABLE_TIKA", "false").lower() == "true"
    TIKA_REQUIRE_LOCAL_JAR = os.getenv("TIKA_REQUIRE_LOCAL_JAR", "true").lower() == "true"
    TIKA_LOCAL_JAR_PATH = os.getenv("TIKA_LOCAL_JAR_PATH", "")
    ENABLE_CLAMAV = os.getenv("ENABLE_CLAMAV", "true").lower() == "true"
    ENABLE_PDF_OPTIONAL_TOOLS = os.getenv("ENABLE_PDF_OPTIONAL_TOOLS", "false").lower() == "true"

    APP_NAME = "DocDeep"
    APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
    APP_TAGLINE = "Local scanner for suspicious PDF and Office files"


class TestConfig(AppConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    ENABLE_TIKA = False
    ENABLE_CLAMAV = False
    ENABLE_PDF_OPTIONAL_TOOLS = False


def config_to_dict(config: object) -> dict:
    """Expose a dict-like view of uppercase config values."""
    out: dict[str, object] = {}
    for name in dir(config):
        if name.isupper():
            out[name] = getattr(config, name)
    return out
