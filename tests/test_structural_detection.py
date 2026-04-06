from pathlib import Path

from app.analyzers.pdf_analyzer import PDFAnalyzer


def test_pdf_analyzer_flags_broken_pdf_structure(tmp_path: Path):
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"not-a-real-pdf <?php echo 'x'; ?>")
    result = PDFAnalyzer().analyze(broken)
    types = {f.get("type") for f in result.get("findings", [])}
    assert "malformed_pdf_header" in types
    assert "malformed_pdf_eof" in types
