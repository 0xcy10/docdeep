from app.services.scoring import score_report


def test_scoring_strong_signals_high_risk():
    report = {
        "findings": [
            {
                "category": "macro",
                "type": "vba_macro_present",
                "severity": "high",
                "message": "VBA macro detected",
            },
            {
                "category": "signature",
                "type": "yara_match",
                "severity": "high",
                "message": "YARA match",
            },
        ]
    }
    scored = score_report(report)
    assert scored["score"] >= 60
    assert scored["verdict"] in {"suspicious", "high_risk", "critical"}
    assert scored["confidence"] in {"medium", "high"}


def test_scoring_weak_signals_do_not_go_critical():
    report = {
        "findings": [
            {
                "category": "obfuscation",
                "type": "high_entropy",
                "severity": "medium",
                "message": "High entropy",
            },
            {
                "category": "structural",
                "type": "type_mismatch",
                "severity": "medium",
                "message": "Mismatch",
            },
            {
                "category": "external_links",
                "type": "uri_action",
                "severity": "low",
                "message": "URI marker",
            },
        ]
    }
    scored = score_report(report)
    assert scored["score"] < 70
    assert scored["verdict"] != "critical"
