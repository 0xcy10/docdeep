from __future__ import annotations

import hashlib
from pathlib import Path


def compute_hashes(file_path: Path, chunk_size: int = 1024 * 1024) -> dict:
    md5 = hashlib.md5()  # nosec B324
    sha1 = hashlib.sha1()  # nosec B324
    sha256 = hashlib.sha256()

    with file_path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            md5.update(chunk)
            sha1.update(chunk)
            sha256.update(chunk)

    return {
        "md5": md5.hexdigest(),
        "sha1": sha1.hexdigest(),
        "sha256": sha256.hexdigest(),
    }
