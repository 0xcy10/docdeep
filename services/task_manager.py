from __future__ import annotations

import json
import logging
import threading
import uuid
from pathlib import Path

from core.exceptions import ScanCancelledError
from services.result_repository import save_scan_result
from services.scan_service import ScanService


logger = logging.getLogger(__name__)


class ScanTaskManager:
    """Background task manager shared by Flask and desktop flows."""

    def __init__(self, config: dict, persist_result: callable | None = None):
        self.config = config
        self.persist_result = persist_result or (lambda bundle, report: save_scan_result(bundle, report))
        self._tasks: dict[str, dict] = {}
        self._cancel_events: dict[str, threading.Event] = {}
        self._lock = threading.Lock()

    def start_file_scan(self, file_path: Path, original_name: str) -> str:
        task_id = str(uuid.uuid4())
        cancel_event = threading.Event()
        self._cancel_events[task_id] = cancel_event
        self._set_task(
            task_id,
            {
                "task_id": task_id,
                "status": "queued",
                "progress": 0,
                "message": "Queued",
                "scan_id": None,
                "error": None,
                "file_name": original_name,
                "summary": "",
            },
        )
        worker = threading.Thread(
            target=self._run_task,
            args=(task_id, Path(file_path), original_name, cancel_event),
            daemon=True,
        )
        worker.start()
        return task_id

    def cancel(self, task_id: str) -> bool:
        event = self._cancel_events.get(task_id)
        if not event:
            return False
        event.set()
        self._set_task(task_id, {"message": "Cancelling", "status": "running"})
        return True

    def get_task(self, task_id: str) -> dict | None:
        with self._lock:
            task = self._tasks.get(task_id)
            return dict(task) if task else None

    def dump_task_state_json(self, task_id: str) -> str:
        return json.dumps(self.get_task(task_id) or {})

    def _run_task(
        self,
        task_id: str,
        file_path: Path,
        original_name: str,
        cancel_event: threading.Event,
    ) -> None:
        self._set_task(task_id, {"status": "running", "progress": 5, "message": "Starting"})
        service = ScanService(self.config)
        try:
            bundle = service.run_scan(
                file_path,
                original_name,
                progress_cb=lambda pct, msg: self._set_task(task_id, {"progress": pct, "message": msg}),
                cancel_event=cancel_event,
            )
            report = bundle["report"]
            self._set_task(task_id, {"progress": 90, "message": "Saving result"})
            row = self.persist_result(bundle, report)
            self._set_task(
                task_id,
                {
                    "status": "completed",
                    "progress": 100,
                    "message": "Completed",
                    "scan_id": row.id,
                    "summary": report.get("summary_text", ""),
                },
            )
        except ScanCancelledError as exc:
            self._set_task(
                task_id,
                {
                    "status": "cancelled",
                    "progress": 0,
                    "message": "Cancelled",
                    "error": str(exc),
                },
            )
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Scan task failed for %s", original_name)
            self._set_task(
                task_id,
                {
                    "status": "failed",
                    "progress": 100,
                    "message": "Failed",
                    "error": str(exc),
                },
            )

    def _set_task(self, task_id: str, payload: dict) -> None:
        with self._lock:
            current = self._tasks.get(task_id, {})
            current.update(payload)
            self._tasks[task_id] = current
