from __future__ import annotations

import json

from flask import Blueprint, Response, render_template

from app.db import db
from app.models import ScanResult


exports_bp = Blueprint("exports", __name__, url_prefix="/exports")


@exports_bp.get("/json/<int:scan_id>")
def export_json(scan_id: int):
    scan = db.session.get(ScanResult, scan_id)
    if not scan:
        return Response("not found", status=404)
    payload = json.dumps(scan.report_json, indent=2)
    return Response(
        payload,
        mimetype="application/json",
        headers={
            "Content-Disposition": f"attachment; filename=docdeep_report_{scan_id}.json"
        },
    )


@exports_bp.get("/html/<int:scan_id>")
def export_html(scan_id: int):
    scan = db.session.get(ScanResult, scan_id)
    if not scan:
        return Response("not found", status=404)
    html = render_template("result.html", scan=scan, report=scan.report_json, live_task=None, export_mode=True)
    return Response(
        html,
        mimetype="text/html",
        headers={
            "Content-Disposition": f"attachment; filename=docdeep_report_{scan_id}.html"
        },
    )
