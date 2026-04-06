from __future__ import annotations

from pathlib import Path

from services.scan_service import ScanService


def run_deep_scan(
    file_path: Path,
    original_name: str,
    config: dict,
    progress_cb: callable | None = None,
    cancel_event=None,
) -> dict:
    return ScanService(config).run_scan(file_path, original_name, progress_cb=progress_cb, cancel_event=cancel_event)
