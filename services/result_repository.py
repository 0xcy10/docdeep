from __future__ import annotations

from typing import Iterable

from app.db import db
from app.models import ScanResult


def save_scan_result(bundle: dict, report: dict) -> ScanResult:
    """Persist a scan result and return the ORM row."""
    row = ScanResult(
        file_name=bundle["file_name"],
        file_path=bundle["file_path"],
        file_type=bundle["file_type"],
        mime_type=bundle["mime_type"],
        file_size=bundle["file_size"],
        verdict=report["verdict"],
        score=report["score"],
        confidence=report["confidence"],
        report_json=report,
    )
    db.session.add(row)
    db.session.commit()
    return row


def get_recent_scans(limit: int = 10) -> list[ScanResult]:
    return ScanResult.query.order_by(ScanResult.created_at.desc()).limit(limit).all()


def get_scan_stats(limit: int = 24) -> dict:
    rows = get_recent_scans(limit=limit)
    total_scans = len(rows)
    avg_score = round(sum(row.score for row in rows) / total_scans) if total_scans else 0
    high_risk_count = sum(1 for row in rows if row.verdict in {"high_risk", "critical"})
    suspicious_count = sum(1 for row in rows if row.verdict == "suspicious")
    return {
        "recent": rows,
        "total_scans": total_scans,
        "avg_score": avg_score,
        "high_risk_count": high_risk_count,
        "suspicious_count": suspicious_count,
    }


def to_recent_file_rows(rows: Iterable[ScanResult]) -> list[dict]:
    return [
        {
            "id": row.id,
            "file_name": row.file_name,
            "verdict": row.verdict,
            "score": row.score,
            "created_at": row.created_at,
        }
        for row in rows
    ]
