from __future__ import annotations

import re
import zipfile
from pathlib import Path

from .base import BaseAnalyzer, normalized_engine_result


AUTOEXEC_PATTERNS = (
    "autoopen",
    "document_open",
    "workbook_open",
    "auto_open",
    "autoclose",
)
SUSPICIOUS_VBA = (
    "shell",
    "createobject",
    "wscript",
    "powershell",
    "cmd.exe",
    "urlmon",
    "msxml2.xmlhttp",
)


class OfficeAnalyzer(BaseAnalyzer):
    name = "office"

    def analyze(self, file_path: Path, context: dict | None = None) -> dict:
        findings: list[dict] = []
        raw: dict = {"oletools": {}, "ooxml_links": [], "structural_checks": {}}

        try:
            oletools_data = self._run_oletools_if_available(file_path)
            raw["oletools"] = oletools_data
            macro_text = oletools_data.get("macro_text", "")

            if oletools_data.get("has_macros"):
                findings.append(
                    {
                        "category": "macro",
                        "type": "vba_macro_present",
                        "severity": "high",
                        "message": "VBA macro streams detected",
                    }
                )

            lower_macro = macro_text.lower()
            for auto in AUTOEXEC_PATTERNS:
                if auto in lower_macro:
                    evidence = self._extract_line_snippet(macro_text, auto)
                    findings.append(
                        {
                            "category": "macro",
                            "type": "autoexec_pattern",
                            "severity": "high",
                            "message": f"Auto-exec macro pattern found: {auto}",
                            "evidence": [evidence] if evidence else [],
                        }
                    )
            for kw in SUSPICIOUS_VBA:
                if kw in lower_macro:
                    evidence = self._extract_line_snippet(macro_text, kw)
                    findings.append(
                        {
                            "category": "macro",
                            "type": "suspicious_vba_keyword",
                            "severity": "high",
                            "message": f"Suspicious VBA keyword found: {kw}",
                            "evidence": [evidence] if evidence else [],
                        }
                    )

            if "dde" in lower_macro:
                findings.append(
                    {
                        "category": "macro",
                        "type": "dde_indicator",
                        "severity": "high",
                        "message": "DDE indicator found in macro text",
                    }
                )

            if file_path.suffix.lower() in {".docx", ".xlsx"}:
                structural = self._check_ooxml_structure(file_path)
                raw["structural_checks"] = structural
                if structural.get("status") == "broken":
                    findings.append(
                        {
                            "category": "structural",
                            "type": "broken_ooxml_container",
                            "severity": "high",
                            "message": f"OOXML container appears broken: {structural.get('error')}",
                        }
                    )
                links = self._extract_ooxml_external_links(file_path)
                raw["ooxml_links"] = links
                for link in links:
                    findings.append(
                        {
                            "category": "external_links",
                            "type": "ooxml_external_relationship",
                            "severity": "medium",
                            "message": f"External relationship found: {link}",
                        }
                    )

            return normalized_engine_result(
                engine="office_analyzer",
                available=True,
                status="ok",
                findings=findings,
                raw=raw,
            )
        except Exception as exc:  # pragma: no cover - defensive
            return normalized_engine_result(
                engine="office_analyzer",
                available=True,
                status="error",
                findings=findings,
                raw=raw,
                error=str(exc),
            )

    def _run_oletools_if_available(self, file_path: Path) -> dict:
        try:
            from oletools.olevba import VBA_Parser  # type: ignore
        except Exception:
            return {
                "available": False,
                "status": "not_configured",
                "has_macros": False,
                "macro_text": "",
                "keywords": [],
            }

        parser = VBA_Parser(str(file_path))
        macro_text_chunks: list[str] = []
        has_macros = False
        try:
            has_macros = parser.detect_vba_macros()
            if has_macros:
                for _, _, _, code in parser.extract_macros():
                    macro_text_chunks.append(code or "")
            full_text = "\n".join(macro_text_chunks)
            return {
                "available": True,
                "status": "ok",
                "has_macros": has_macros,
                "macro_text": full_text[:50000],
                "keywords": re.findall(r"[A-Za-z_]{4,}", full_text)[:200],
            }
        finally:
            parser.close()

    def _extract_ooxml_external_links(self, file_path: Path) -> list[str]:
        links: list[str] = []
        try:
            with zipfile.ZipFile(file_path) as archive:
                rel_files = [name for name in archive.namelist() if name.endswith(".rels")]
                for rel_name in rel_files:
                    content = archive.read(rel_name).decode("utf-8", errors="ignore")
                    links.extend(re.findall(r'Target="([^"]+)"[^>]*TargetMode="External"', content))
        except Exception:
            return []
        return list(dict.fromkeys(links))

    def _check_ooxml_structure(self, file_path: Path) -> dict:
        try:
            with zipfile.ZipFile(file_path) as archive:
                bad = archive.testzip()
                if bad:
                    return {"status": "broken", "error": f"Corrupt member: {bad}"}
                return {"status": "ok"}
        except Exception as exc:
            return {"status": "broken", "error": str(exc)}

    def _extract_line_snippet(self, text: str, token: str) -> str:
        for line in text.splitlines():
            if token.lower() in line.lower():
                clean = re.sub(r"\s+", " ", line).strip()
                return clean[:220]
        return ""
