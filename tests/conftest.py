from __future__ import annotations

import io
from pathlib import Path

import pytest

from app import create_app
from app.config import TestConfig
from app.db import db
from app.models import ScanResult


@pytest.fixture()
def app(tmp_path: Path):
    class LocalTestConfig(TestConfig):
        UPLOAD_FOLDER = str(tmp_path / "uploads")
        TEMP_WORKSPACE_FOLDER = str(tmp_path / "workspace")
        YARA_RULES_PATH = str(Path(__file__).resolve().parents[1] / "rules" / "yara")

    flask_app = create_app(LocalTestConfig)
    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def seeded_scan(app):
    with app.app_context():
        scan = ScanResult(
            file_name="sample.pdf",
            file_path="/tmp/sample.pdf",
            file_type="pdf",
            mime_type="application/pdf",
            file_size=120,
            verdict="low_risk",
            score=22,
            confidence="medium",
            report_json={
                "score": 22,
                "verdict": "low_risk",
                "confidence": "medium",
                "reasons": ["Test reason"],
                "file": {
                    "hashes": {
                        "sha256": "a" * 64,
                        "sha1": "b" * 40,
                        "md5": "c" * 32,
                    }
                },
                "metadata": {},
                "engines": {},
                "iocs": {
                    "urls": [],
                    "emails": [],
                    "ips": [],
                    "domains": [],
                    "suspicious_commands": [],
                },
                "findings": [],
            },
        )
        db.session.add(scan)
        db.session.commit()
        return scan.id


@pytest.fixture()
def sample_pdf_file():
    data = b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog /OpenAction 2 0 R /JavaScript (app.alert('x')) >>\nendobj\n"
    return io.BytesIO(data)
