from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class BaseAnalyzer(ABC):
    name = "base"

    @abstractmethod
    def analyze(self, file_path: Path, context: dict | None = None) -> dict:
        raise NotImplementedError


def normalized_engine_result(
    engine: str,
    available: bool,
    status: str,
    findings: list[dict] | None = None,
    raw: dict | list | str | None = None,
    error: str | None = None,
) -> dict:
    return {
        "engine": engine,
        "available": available,
        "status": status,
        "findings": findings or [],
        "raw": raw or {},
        "error": error,
    }
