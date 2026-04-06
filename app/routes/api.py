from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request, url_for

from core.explanations import enrich_report
from app.db import db
from app.models import ScanResult


api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.post("/scan")
def start_scan():
    if "file" not in request.files:
        return jsonify({"error": "file missing"}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "filename missing"}), 400

    orchestrator = current_app.extensions["scan_orchestrator"]
    try:
        task_id = orchestrator.start_scan(file)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(
        {
            "task_id": task_id,
            "status_url": url_for("api.scan_status", task_id=task_id),
            "live_url": url_for("pages.live_result", task_id=task_id),
        }
    )


@api_bp.get("/scan/<task_id>")
def scan_status(task_id: str):
    task = current_app.extensions["scan_orchestrator"].get_task(task_id)
    if not task:
        return jsonify({"error": "task not found"}), 404
    return jsonify(task)


@api_bp.post("/scan/<task_id>/cancel")
def cancel_scan(task_id: str):
    cancelled = current_app.extensions["scan_orchestrator"].cancel_scan(task_id)
    if not cancelled:
        return jsonify({"error": "task not found"}), 404
    return jsonify({"task_id": task_id, "status": "cancelling"})


@api_bp.get("/scan-record/<int:scan_id>")
def scan_record(scan_id: int):
    scan = db.session.get(ScanResult, scan_id)
    if not scan:
        return jsonify({"error": "not found"}), 404
    payload = scan.to_dict()
    payload["report"] = enrich_report(payload["report"])
    return jsonify(payload)
