from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path

from flask import Flask
from werkzeug.datastructures import FileStorage

from services.result_repository import save_scan_result
from app.utils.files import copy_upload, is_allowed_extension, sanitized_name
from services.task_manager import ScanTaskManager


logger = logging.getLogger(__name__)


class ScanOrchestrator:
    """Flask-facing wrapper around the shared background scan task manager."""

    def __init__(self, app: Flask):
        self.app = app
        self._manager = ScanTaskManager(app.config, persist_result=self._persist_result)

    def start_scan(self, upload: FileStorage) -> str:
        filename = sanitized_name(upload.filename or "document")
        if not is_allowed_extension(filename, self.app.config["ALLOWED_EXTENSIONS"]):
            raise ValueError("Unsupported file type")

        upload_dir = Path(self.app.config["UPLOAD_FOLDER"])
        upload_dir.mkdir(parents=True, exist_ok=True)
        stored_path = upload_dir / f"{uuid.uuid4()}_{filename}"
        copy_upload(upload, stored_path)
        task_id = self._manager.start_file_scan(stored_path, filename)
        logger.info("Started web scan task %s for %s", task_id, filename)
        return task_id

    def get_task(self, task_id: str) -> dict | None:
        return self._manager.get_task(task_id)

    def cancel_scan(self, task_id: str) -> bool:
        return self._manager.cancel(task_id)

    def dump_task_state_json(self, task_id: str) -> str:
        return json.dumps(self.get_task(task_id) or {})

    def _persist_result(self, bundle: dict, report: dict):
        with self.app.app_context():
            return save_scan_result(bundle, report)
