from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote

from flask import Flask

from adapters.diagnostics import collect_engine_status
from core.logging_config import configure_logging
from app.config import Config
from app.db import db
from app.routes.api import api_bp
from app.routes.exports import exports_bp
from app.routes.pages import pages_bp
from app.services.scan_orchestrator import ScanOrchestrator


def create_app(config_object: type[Config] = Config) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_object)
    configure_logging(app.config["LOG_FILE"])

    _ensure_sqlite_parent_dir(app.config["SQLALCHEMY_DATABASE_URI"])
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["TEMP_WORKSPACE_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    with app.app_context():
        from app import models  # noqa: F401

        db.create_all()

    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(exports_bp)

    app.extensions["scan_orchestrator"] = ScanOrchestrator(app)

    @app.context_processor
    def inject_globals() -> dict:
        return {
            "app_name": app.config["APP_NAME"],
            "app_version": app.config["APP_VERSION"],
            "app_tagline": app.config["APP_TAGLINE"],
            "engine_status": collect_engine_status(app.config),
        }

    return app


def _ensure_sqlite_parent_dir(database_uri: str) -> None:
    if not database_uri.startswith("sqlite:///"):
        return
    db_path = database_uri.replace("sqlite:///", "", 1)
    db_file = Path(unquote(db_path))
    if not db_file.is_absolute():
        return
    db_file.parent.mkdir(parents=True, exist_ok=True)
