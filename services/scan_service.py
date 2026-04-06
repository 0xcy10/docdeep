from __future__ import annotations

import logging
import threading
from pathlib import Path

from core.exceptions import ScanCancelledError
from core.explanations import enrich_report

from app.analyzers.clamav_analyzer import ClamAVAnalyzer
from app.analyzers.office_analyzer import OfficeAnalyzer
from app.analyzers.pdf_analyzer import PDFAnalyzer
from app.analyzers.yara_analyzer import YaraAnalyzer
from app.services.hash_service import compute_hashes
from app.services.ioc_service import extract_iocs, stringify_for_ioc
from app.services.metadata_service import extract_metadata
from app.services.report_service import build_base_report
from app.services.scoring import score_report
from app.utils.entropy import estimate_entropy
from app.utils.files import detect_magic_type, guess_mime, has_suspicious_double_extension


logger = logging.getLogger(__name__)


class ScanService:
    """UI-independent document scan orchestration service."""

    def __init__(self, config: dict):
        self.config = config

    def run_scan(
        self,
        file_path: Path,
        original_name: str,
        progress_cb: callable | None = None,
        cancel_event: threading.Event | None = None,
    ) -> dict:
        file_path = Path(file_path)
        ext = file_path.suffix.lower().lstrip(".")
        mime = guess_mime(file_path)
        magic_type = detect_magic_type(file_path)
        file_size = file_path.stat().st_size
        entropy = estimate_entropy(file_path)
        hashes = compute_hashes(file_path)

        self._check_cancel(cancel_event)
        self._progress(progress_cb, 12, "Preparing file")

        metadata = extract_metadata(
            file_path,
            enable_tika=self.config.get("ENABLE_TIKA", True),
            require_local_jar=self.config.get("TIKA_REQUIRE_LOCAL_JAR", True),
            local_jar_path=self.config.get("TIKA_LOCAL_JAR_PATH", ""),
        )

        self._check_cancel(cancel_event)
        self._progress(progress_cb, 40, "Running analyzers")
        triage_findings = self._build_file_findings(original_name, ext, mime, magic_type, entropy)
        engines = self._run_engines(file_path, ext, cancel_event)

        file_info = {
            "name": original_name,
            "path": str(file_path),
            "extension": ext,
            "mime_type": mime,
            "magic_type": magic_type,
            "size": file_size,
            "entropy": entropy,
            "hashes": hashes,
        }
        engines["file_checks"] = {
            "engine": "file_checks",
            "available": True,
            "status": "ok",
            "findings": triage_findings,
            "raw": file_info,
            "error": None,
        }

        self._check_cancel(cancel_event)
        self._progress(progress_cb, 72, "Extracting indicators")
        text_blobs = [metadata.get("text", ""), "\n".join(f.get("message", "") for f in triage_findings)]
        for engine_data in engines.values():
            text_blobs.append(stringify_for_ioc(engine_data))
        iocs = extract_iocs(*text_blobs)

        report = build_base_report(file_info=file_info, engines=engines, metadata=metadata, iocs=iocs)
        report.update(score_report(report))
        enrich_report(report)

        logger.info("Scan completed for %s verdict=%s score=%s", original_name, report["verdict"], report["score"])
        return {
            "report": report,
            "file_type": ext,
            "mime_type": mime,
            "file_size": file_size,
            "file_path": str(file_path),
            "file_name": original_name,
        }

    def _run_engines(self, file_path: Path, ext: str, cancel_event: threading.Event | None) -> dict:
        engines: dict[str, dict] = {}

        if ext == "pdf":
            self._check_cancel(cancel_event)
            engines["pdf_analyzer"] = PDFAnalyzer(
                enable_optional_tools=self.config.get("ENABLE_PDF_OPTIONAL_TOOLS", False)
            ).analyze(file_path)

        if ext in {"doc", "docx", "xls", "xlsx", "rtf"}:
            self._check_cancel(cancel_event)
            engines["office_analyzer"] = OfficeAnalyzer().analyze(file_path)

        self._check_cancel(cancel_event)
        engines["yara"] = YaraAnalyzer(Path(self.config.get("YARA_RULES_PATH", "rules/yara"))).analyze(file_path)
        self._check_cancel(cancel_event)
        engines["clamav"] = ClamAVAnalyzer(enabled=self.config.get("ENABLE_CLAMAV", True)).analyze(file_path)

        for key, value in list(engines.items()):
            if not isinstance(value, dict):
                engines[key] = {
                    "engine": key,
                    "available": True,
                    "status": "error",
                    "findings": [],
                    "raw": {},
                    "error": "non-dict analyzer output",
                }
            else:
                value.setdefault("engine", key)
                value.setdefault("available", True)
                value.setdefault("status", "ok")
                value.setdefault("findings", [])
                value.setdefault("raw", {})
                value.setdefault("error", None)
        return engines

    def _build_file_findings(
        self,
        original_name: str,
        ext: str,
        mime: str,
        magic_type: str,
        entropy: float,
    ) -> list[dict]:
        findings: list[dict] = []
        if has_suspicious_double_extension(original_name):
            findings.append(
                {
                    "category": "structural",
                    "type": "double_extension",
                    "severity": "medium",
                    "message": "Suspicious double extension detected in filename",
                }
            )
        if entropy >= 7.7:
            findings.append(
                {
                    "category": "obfuscation",
                    "type": "high_entropy",
                    "severity": "medium",
                    "message": f"High entropy content observed ({entropy})",
                }
            )
        if ext == "pdf" and "pdf" not in mime:
            findings.append(
                {
                    "category": "structural",
                    "type": "type_mismatch",
                    "severity": "high",
                    "message": f"Extension/MIME mismatch: .pdf vs {mime}",
                }
            )
        if ext == "pdf" and magic_type not in {"pdf", "unknown"}:
            findings.append(
                {
                    "category": "structural",
                    "type": "magic_type_mismatch",
                    "severity": "high",
                    "message": f"Extension/magic mismatch: .pdf vs {magic_type}",
                }
            )
        return findings

    def _progress(self, progress_cb: callable | None, pct: int, msg: str) -> None:
        if progress_cb:
            progress_cb(pct, msg)

    def _check_cancel(self, cancel_event: threading.Event | None) -> None:
        if cancel_event and cancel_event.is_set():
            logger.info("Scan cancelled before completion")
            raise ScanCancelledError("Scan cancelled by user")
