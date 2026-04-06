from __future__ import annotations

from datetime import datetime


def normalize_findings(engines: dict) -> list[dict]:
    out: list[dict] = []
    for name, result in engines.items():
        for finding in result.get("findings", []):
            item = {
                "engine": name,
                "category": finding.get("category", "general"),
                "type": finding.get("type", "signal"),
                "severity": finding.get("severity", "medium"),
                "message": finding.get("message", ""),
            }
            for k, v in finding.items():
                if k not in item:
                    item[k] = v
            out.append(item)
    return out


def build_base_report(file_info: dict, engines: dict, metadata: dict, iocs: dict) -> dict:
    return {
        "schema_version": "1.0",
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "file": file_info,
        "engines": engines,
        "metadata": metadata,
        "iocs": iocs,
        "findings": normalize_findings(engines),
    }
