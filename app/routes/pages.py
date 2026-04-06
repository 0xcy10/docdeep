from __future__ import annotations

from flask import Blueprint, abort, current_app, redirect, render_template, request, url_for

from adapters.diagnostics import collect_engine_status
from core.explanations import enrich_report
from app.db import db
from app.models import ScanResult
from services.result_repository import get_recent_scans, get_scan_stats


pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def index():
    stats = get_scan_stats(limit=24)
    return render_template(
        "index.html",
        recent=stats["recent"][:6],
        total_scans=stats["total_scans"],
        avg_score=stats["avg_score"],
        high_risk_count=stats["high_risk_count"],
        suspicious_count=stats["suspicious_count"],
    )


@pages_bp.get("/lite")
def lite():
    recent = get_recent_scans(limit=10)
    return render_template("lite.html", recent=recent)


@pages_bp.get("/history")
def history():
    q = ScanResult.query.order_by(ScanResult.created_at.desc())

    verdict = request.args.get("verdict")
    if verdict:
        q = q.filter_by(verdict=verdict)

    rows = q.limit(200).all()
    return render_template("history.html", scans=rows, selected_verdict=verdict)


@pages_bp.get("/histroy")
def history_typo_alias():
    return redirect(url_for("pages.history"))


@pages_bp.get("/results/<int:scan_id>")
def result(scan_id: int):
    scan = db.session.get(ScanResult, scan_id)
    if not scan:
        abort(404)
    report = enrich_report(scan.report_json)
    return render_template("result.html", scan=scan, report=report, live_task=None)


@pages_bp.get("/live/<task_id>")
def live_result(task_id: str):
    task = current_app.extensions["scan_orchestrator"].get_task(task_id)
    if not task:
        return redirect(url_for("pages.index"))
    if task.get("status") == "completed" and task.get("scan_id"):
        return redirect(url_for("pages.result", scan_id=task["scan_id"]))
    return render_template("result.html", scan=None, report=None, live_task=task)


@pages_bp.get("/settings")
def settings():
    availability = collect_engine_status(current_app.config)
    return render_template("settings.html", availability=availability)
