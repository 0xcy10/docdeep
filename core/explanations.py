from __future__ import annotations


def enrich_report(report: dict) -> dict:
    """Add user-facing explanation fields without changing scan logic."""
    reasons = report.get("reasons", [])
    iocs = report.get("iocs", {})
    report["summary_text"] = _build_summary(report)
    report["confidence_explanation"] = _confidence_explanation(report)
    report["indicator_groups"] = {
        "network": {
            "label": "Network",
            "items": list(iocs.get("urls", [])) + list(iocs.get("domains", [])) + list(iocs.get("ips", [])),
        },
        "identity": {
            "label": "Identity",
            "items": list(iocs.get("emails", [])),
        },
        "commands": {
            "label": "Commands",
            "items": list(iocs.get("suspicious_commands", [])),
        },
    }
    report["top_reasons"] = reasons[:5]
    return report


def _build_summary(report: dict) -> str:
    verdict = str(report.get("verdict", "unknown")).replace("_", " ")
    reasons = list(report.get("reasons", []))[:2]
    if reasons:
        joined = " + ".join(_simplify_reason(reason) for reason in reasons)
        return f"{verdict.title()} due to {joined}"
    return f"{verdict.title()} based on the current scan results"


def _confidence_explanation(report: dict) -> str:
    confidence = report.get("confidence", "low")
    findings = report.get("findings", [])
    categories = len({finding.get("category", "unknown") for finding in findings})
    if confidence == "high":
        return f"High confidence because the scan found multiple signals across {categories} categories."
    if confidence == "medium":
        return f"Medium confidence because the scan found several indicators, but not all engines agreed."
    return "Low confidence because the scan found limited evidence."


def _simplify_reason(reason: str) -> str:
    lowered = reason.lower()
    replacements = {
        "auto-exec": "macro auto-execution",
        "url": "external links",
        "javascript": "script markers",
        "embedded": "embedded content",
    }
    for key, value in replacements.items():
        if key in lowered:
            return value
    return lowered
