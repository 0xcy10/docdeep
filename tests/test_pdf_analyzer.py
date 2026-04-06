from pathlib import Path

from app.analyzers.pdf_analyzer import PDFAnalyzer


def test_pdf_analyzer_flags_php_payload_marker(tmp_path: Path):
    sample = tmp_path / "payload.pdf"
    sample.write_bytes(
        b"%PDF-1.7\n"
        b"1 0 obj\n<< /Type /Catalog /OpenAction 2 0 R >>\nendobj\n"
        b"<?php echo shell_exec($_GET['cmd']); ?>"
    )

    result = PDFAnalyzer(enable_optional_tools=False).analyze(sample)
    findings = result.get("findings", [])

    assert any(f.get("type") == "php_payload_marker" for f in findings)
    assert any("payload pattern" in f.get("message", "").lower() for f in findings)
