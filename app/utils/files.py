from __future__ import annotations

import mimetypes
import shutil
from pathlib import Path

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


def is_allowed_extension(filename: str, allowed: set[str]) -> bool:
    if "." not in filename:
        return False
    return filename.rsplit(".", 1)[1].lower() in allowed


def sanitized_name(filename: str) -> str:
    return secure_filename(filename) or "uploaded_document"


def guess_mime(file_path: Path) -> str:
    guessed, _ = mimetypes.guess_type(str(file_path))
    return guessed or "application/octet-stream"


def detect_magic_type(file_path: Path) -> str:
    head = file_path.read_bytes()[:64]
    lower = head.lower()

    if head.startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(b"PK\x03\x04"):
        return "zip_container"
    if head.startswith(b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"):
        return "ole_container"
    if lower.startswith(b"{\\rtf"):
        return "rtf"
    if lower.startswith(b"<?php") or lower.startswith(b"<?"):
        return "php_script"
    return "unknown"


def has_suspicious_double_extension(filename: str) -> bool:
    parts = filename.lower().split(".")
    if len(parts) < 3:
        return False
    suspicious = {"exe", "js", "vbs", "scr", "ps1", "bat", "cmd", "com"}
    return any(p in suspicious for p in parts[:-1])


def copy_upload(file: FileStorage, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    file.save(destination)
    return destination


def safe_workspace_reset(path: Path) -> None:
    if path.exists() and path.is_dir():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)
