from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .base import BaseAnalyzer, normalized_engine_result


PDF_MARKERS = {
    r"/JavaScript": "javascript_marker",
    r"/JS": "javascript_short_marker",
    r"/OpenAction": "open_action",
    r"/Launch": "launch_action",
    r"/URI": "uri_action",
    r"/SubmitForm": "submit_form",
    r"/RichMedia": "rich_media",
    r"/EmbeddedFile": "embedded_file",
    r"/ObjStm": "object_stream",
    r"/Encrypt": "encryption_hint",
}

PAYLOAD_PATTERNS = {
    r"<\?php": "php_open_tag",
    r"eval\s*\(\s*base64_decode\s*\(": "php_eval_base64_decode",
    r"shell_exec\s*\(": "php_shell_exec",
    r"passthru\s*\(": "php_passthru",
    r"system\s*\(\s*\$_(GET|POST|REQUEST)": "php_system_user_input",
    r"assert\s*\(\s*\$_(GET|POST|REQUEST)": "php_assert_user_input",
    r"powershell(\.exe)?\s+-enc": "powershell_encoded_command",
}


class PDFAnalyzer(BaseAnalyzer):
    name = "pdf"

    def __init__(self, enable_optional_tools: bool = False):
        self.enable_optional_tools = enable_optional_tools

    def analyze(self, file_path: Path, context: dict | None = None) -> dict:
        findings: list[dict] = []
        raw = {"marker_counts": {}, "payload_hits": {}, "structural_checks": {}, "optional_tools": {}}
        try:
            data = file_path.read_bytes()[:8 * 1024 * 1024]
            text = data.decode("latin-1", errors="ignore")
            findings.extend(self._check_structure(data))
            raw["structural_checks"] = self._structure_status(data)
            for pattern, marker_type in PDF_MARKERS.items():
                count = len(re.findall(pattern, text, flags=re.IGNORECASE))
                if count:
                    raw["marker_counts"][marker_type] = count
                    findings.append(
                        {
                            "category": "pdf_active_content",
                            "type": marker_type,
                            "severity": "medium" if count < 3 else "high",
                            "message": f"Detected marker {marker_type} ({count} hits)",
                        }
                    )

            for pattern, payload_type in PAYLOAD_PATTERNS.items():
                matches = list(re.finditer(pattern, text, flags=re.IGNORECASE))
                count = len(matches)
                if count:
                    raw["payload_hits"][payload_type] = count
                    snippets = [self._snippet(text, m.start(), m.end()) for m in matches[:3]]
                    findings.append(
                        {
                            "category": "known_bad",
                            "type": "php_payload_marker",
                            "severity": "critical" if "php_" in payload_type else "high",
                            "message": f"Detected suspicious payload pattern {payload_type} ({count} hits)",
                            "evidence": snippets,
                        }
                    )

            if self.enable_optional_tools:
                raw["optional_tools"] = self._run_optional_tools(file_path)

            return normalized_engine_result(
                engine="pdf_analyzer",
                available=True,
                status="ok",
                findings=findings,
                raw=raw,
            )
        except Exception as exc:  # pragma: no cover - defensive
            return normalized_engine_result(
                engine="pdf_analyzer",
                available=True,
                status="error",
                findings=findings,
                raw=raw,
                error=str(exc),
            )

    def _check_structure(self, data: bytes) -> list[dict]:
        findings: list[dict] = []
        head = data[:12]
        tail = data[-2048:] if len(data) > 2048 else data
        if not head.startswith(b"%PDF-"):
            findings.append(
                {
                    "category": "structural",
                    "type": "malformed_pdf_header",
                    "severity": "high",
                    "message": "PDF header signature is missing or malformed",
                }
            )
        tail_text = tail.decode("latin-1", errors="ignore")
        whole_text = data.decode("latin-1", errors="ignore")
        if "%%EOF" not in tail_text:
            findings.append(
                {
                    "category": "structural",
                    "type": "malformed_pdf_eof",
                    "severity": "high",
                    "message": "PDF EOF marker (%%EOF) not found near file end",
                }
            )
        if "xref" not in whole_text or "trailer" not in whole_text:
            findings.append(
                {
                    "category": "structural",
                    "type": "malformed_pdf_xref_trailer",
                    "severity": "medium",
                    "message": "PDF xref/trailer structure appears incomplete",
                }
            )
        return findings

    def _structure_status(self, data: bytes) -> dict:
        tail = data[-2048:] if len(data) > 2048 else data
        tail_text = tail.decode("latin-1", errors="ignore")
        whole_text = data.decode("latin-1", errors="ignore")
        return {
            "has_pdf_header": data[:12].startswith(b"%PDF-"),
            "has_eof_near_end": "%%EOF" in tail_text,
            "has_xref": "xref" in whole_text,
            "has_trailer": "trailer" in whole_text,
        }

    def _snippet(self, text: str, start: int, end: int, radius: int = 48) -> str:
        left = max(0, start - radius)
        right = min(len(text), end + radius)
        snippet = text[left:right].replace("\n", " ").replace("\r", " ")
        snippet = re.sub(r"\s+", " ", snippet).strip()
        return snippet[:200]

    def _run_optional_tools(self, file_path: Path) -> dict:
        tools = {
            "pdfid": ["pdfid", str(file_path)],
            "pdf-parser": ["pdf-parser", str(file_path)],
            "peepdf": ["peepdf", "-i", str(file_path)],
        }
        output: dict = {}
        for name, cmd in tools.items():
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                output[name] = {
                    "status": "ok" if proc.returncode == 0 else "error",
                    "stdout": proc.stdout[:3000],
                    "stderr": proc.stderr[:1000],
                }
            except FileNotFoundError:
                output[name] = {"status": "not_configured"}
            except Exception as exc:
                output[name] = {"status": "error", "error": str(exc)}
        return output
