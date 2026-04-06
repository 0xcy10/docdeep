from __future__ import annotations

from datetime import datetime

from .db import db


class ScanResult(db.Model):
    __tablename__ = "scan_results"

    id = db.Column(db.Integer, primary_key=True)
    file_name = db.Column(db.String(512), nullable=False)
    file_path = db.Column(db.String(2048), nullable=False)
    file_type = db.Column(db.String(128), nullable=True)
    mime_type = db.Column(db.String(256), nullable=True)
    file_size = db.Column(db.Integer, nullable=False)

    verdict = db.Column(db.String(64), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    confidence = db.Column(db.String(32), nullable=False)

    report_json = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "file_name": self.file_name,
            "file_path": self.file_path,
            "file_type": self.file_type,
            "mime_type": self.mime_type,
            "file_size": self.file_size,
            "verdict": self.verdict,
            "score": self.score,
            "confidence": self.confidence,
            "report": self.report_json,
            "created_at": self.created_at.isoformat(),
        }
