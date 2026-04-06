from app.services.report_service import build_base_report, normalize_findings


def test_normalize_findings_shape():
    engines = {
        "pdf_analyzer": {
            "findings": [
                {
                    "category": "pdf_active_content",
                    "type": "open_action",
                    "severity": "high",
                    "message": "OpenAction found",
                }
            ]
        }
    }
    findings = normalize_findings(engines)
    assert findings
    assert findings[0]["engine"] == "pdf_analyzer"
    assert findings[0]["type"] == "open_action"


def test_build_report_contains_expected_sections():
    report = build_base_report(
        file_info={"name": "a.pdf"},
        engines={"triage": {"findings": []}},
        metadata={"text_summary": ""},
        iocs={"urls": []},
    )
    for key in ("schema_version", "file", "engines", "metadata", "iocs", "findings"):
        assert key in report
