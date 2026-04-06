from __future__ import annotations

from pathlib import Path


def extract_with_tika(file_path: Path) -> dict:
    try:
        from tika import parser  # type: ignore
    except Exception:
        return {
            "available": False,
            "status": "not_configured",
            "metadata": {},
            "content": "",
        }

    try:
        parsed = parser.from_file(str(file_path))
        return {
            "available": True,
            "status": "ok",
            "metadata": parsed.get("metadata") or {},
            "content": parsed.get("content") or "",
        }
    except Exception as exc:
        return {
            "available": True,
            "status": "error",
            "metadata": {},
            "content": "",
            "error": str(exc),
        }
