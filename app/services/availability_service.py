from __future__ import annotations

import shutil
from pathlib import Path


def get_engine_availability(config: dict) -> dict:
    return {
        "tika": {
            "enabled": bool(config.get("ENABLE_TIKA")),
            "available": _can_import("tika"),
        },
        "oletools": {
            "enabled": True,
            "available": _can_import("oletools"),
        },
        "yara": {
            "enabled": True,
            "available": _can_import("yara") and Path(config.get("YARA_RULES_PATH", "")).exists(),
            "rules_path": config.get("YARA_RULES_PATH"),
        },
        "clamav": {
            "enabled": bool(config.get("ENABLE_CLAMAV")),
            "available": bool(shutil.which("clamscan")),
            "binary": shutil.which("clamscan"),
        },
        "pdf_optional_tools": {
            "enabled": bool(config.get("ENABLE_PDF_OPTIONAL_TOOLS")),
            "pdfid": bool(shutil.which("pdfid")),
            "pdf_parser": bool(shutil.which("pdf-parser")),
            "peepdf": bool(shutil.which("peepdf")),
        },
    }


def _can_import(module_name: str) -> bool:
    try:
        __import__(module_name)
        return True
    except Exception:
        return False
