from __future__ import annotations

import os
from pathlib import Path

from app.analyzers.tika_adapter import extract_with_tika
from app.utils.text import truncate_text


def extract_metadata(
    file_path: Path,
    enable_tika: bool = True,
    require_local_jar: bool = True,
    local_jar_path: str = "",
) -> dict:
    if not enable_tika:
        return {
            "source": "none",
            "available": False,
            "metadata": {},
            "text_summary": "",
            "status": "disabled",
        }

    if require_local_jar:
        jar = Path(local_jar_path).expanduser() if local_jar_path else None
        if not jar or not jar.exists():
            return {
                "source": "none",
                "available": False,
                "metadata": {},
                "text_summary": "",
                "status": "not_configured",
                "error": "Tika local jar is required but not configured/found",
            }
        # tika-python uses this env var for local server jar path.
        os.environ["TIKA_SERVER_JAR"] = str(jar.resolve())

    result = extract_with_tika(file_path)
    metadata = result.get("metadata") or {}
    content = result.get("content") or ""

    normalized = {
        "author": metadata.get("Author") or metadata.get("meta:author"),
        "creator": metadata.get("creator") or metadata.get("dc:creator"),
        "producer": metadata.get("producer") or metadata.get("pdf:producer"),
        "created": metadata.get("Creation-Date") or metadata.get("dcterms:created"),
        "modified": metadata.get("Last-Modified") or metadata.get("dcterms:modified"),
        "page_count": metadata.get("xmpTPg:NPages") or metadata.get("Page-Count"),
        "content_type": metadata.get("Content-Type"),
    }

    return {
        "source": "tika",
        "available": result.get("available", False),
        "status": result.get("status", "unknown"),
        "metadata": normalized,
        "raw_metadata": metadata,
        "text_summary": truncate_text(content, max_len=1500),
        "text": content[:100000],
        "error": result.get("error"),
    }
