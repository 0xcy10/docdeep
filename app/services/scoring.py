from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CategoryRule:
    weight: int
    cap: int


CATEGORY_RULES = {
    "active_content": CategoryRule(weight=20, cap=30),
    "embedded_object": CategoryRule(weight=15, cap=20),
    "macro_script": CategoryRule(weight=25, cap=35),
    "external_comm": CategoryRule(weight=10, cap=20),
    "obfuscation": CategoryRule(weight=10, cap=15),
    "signature": CategoryRule(weight=28, cap=40),
    "structural": CategoryRule(weight=10, cap=15),
    "known_bad": CategoryRule(weight=40, cap=50),
}


def score_report(report: dict) -> dict:
    findings = report.get("findings", [])
    score_buckets = {name: 0 for name in CATEGORY_RULES}
    reasons: list[str] = []
    evidence_quality = 0

    for finding in findings:
        bucket, inc, reason, quality = _map_finding_to_bucket(finding)
        if not bucket:
            continue
        rule = CATEGORY_RULES[bucket]
        score_buckets[bucket] = min(rule.cap, score_buckets[bucket] + inc)
        if reason:
            reasons.append(reason)
        evidence_quality += quality

    score = sum(score_buckets.values())
    # Stability damping: generic weak categories should not alone push critical.
    weak_only_score = (
        score_buckets["obfuscation"] + score_buckets["structural"] + score_buckets["external_comm"]
    )
    strong_present = any(
        score_buckets[k] > 0
        for k in ("macro_script", "active_content", "signature", "known_bad", "embedded_object")
    )
    if not strong_present and weak_only_score > 35:
        score = min(score, 55)

    score = max(0, min(100, score))
    verdict = _verdict_from_score(score)
    confidence = _confidence_from_evidence(findings, evidence_quality)

    return {
        "score": score,
        "verdict": verdict,
        "confidence": confidence,
        "reasons": list(dict.fromkeys(reasons))[:12],
        "score_breakdown": score_buckets,
    }


def _map_finding_to_bucket(finding: dict) -> tuple[str | None, int, str, int]:
    message = finding.get("message", "")
    ftype = (finding.get("type") or "").lower()
    category = (finding.get("category") or "").lower()
    severity = (finding.get("severity") or "medium").lower()
    severity_mult = {"low": 0.5, "medium": 1, "high": 1.25, "critical": 1.5}.get(severity, 1)

    def scaled(base: int) -> int:
        return max(1, int(base * severity_mult))

    if "clamav_detection" in ftype or category == "known_bad":
        return "known_bad", scaled(35), message, 4
    if "yara" in ftype or category == "signature":
        return "signature", scaled(24), message, 3
    if "macro" in category or "vba" in ftype or "dde" in ftype:
        return "macro_script", scaled(24), message, 3
    if category == "pdf_active_content" or ftype in {"open_action", "javascript_marker", "launch_action"}:
        return "active_content", scaled(16), message, 3
    if "embedded" in ftype:
        return "embedded_object", scaled(12), message, 3
    if category == "external_links" or "uri" in ftype:
        return "external_comm", scaled(8), message, 2
    if "entropy" in ftype or "obfus" in ftype:
        return "obfuscation", scaled(8), message, 1
    if "mismatch" in ftype or "malformed" in ftype:
        return "structural", scaled(7), message, 2
    return None, 0, "", 0


def _verdict_from_score(score: int) -> str:
    if score >= 90:
        return "critical"
    if score >= 70:
        return "high_risk"
    if score >= 45:
        return "suspicious"
    if score >= 20:
        return "low_risk"
    return "clean"


def _confidence_from_evidence(findings: list[dict], evidence_quality: int) -> str:
    unique_categories = len(set((f.get("category") or "unknown") for f in findings))
    if evidence_quality >= 9 and unique_categories >= 2:
        return "high"
    if evidence_quality >= 4:
        return "medium"
    return "low"
