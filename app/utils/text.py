from __future__ import annotations

import re


def truncate_text(text: str, max_len: int = 1000) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def safe_lines(text: str, max_lines: int = 50) -> list[str]:
    return (text or "").splitlines()[:max_lines]
