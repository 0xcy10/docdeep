from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .base import BaseAnalyzer, normalized_engine_result


class ClamAVAnalyzer(BaseAnalyzer):
    name = "clamav"

    def __init__(self, enabled: bool = True):
        self.enabled = enabled

    def analyze(self, file_path: Path, context: dict | None = None) -> dict:
        if not self.enabled:
            return normalized_engine_result(
                engine="clamav",
                available=False,
                status="not_configured",
                findings=[],
                raw={"reason": "disabled by config"},
            )

        clamscan = shutil.which("clamscan")
        if not clamscan:
            return normalized_engine_result(
                engine="clamav",
                available=False,
                status="not_configured",
                findings=[],
                raw={"reason": "clamscan not found"},
            )

        findings: list[dict] = []
        raw: dict = {}
        try:
            proc = subprocess.run(
                [clamscan, "--no-summary", str(file_path)],
                capture_output=True,
                text=True,
                timeout=45,
            )
            output = (proc.stdout or "") + "\n" + (proc.stderr or "")
            raw["output"] = output.strip()[:5000]
            if "FOUND" in output:
                signature = output.split("FOUND")[0].split(":")[-1].strip()
                findings.append(
                    {
                        "category": "known_bad",
                        "type": "clamav_detection",
                        "severity": "critical",
                        "message": f"ClamAV detected signature: {signature or 'unknown'}",
                    }
                )
            return normalized_engine_result(
                engine="clamav",
                available=True,
                status="ok",
                findings=findings,
                raw=raw,
            )
        except Exception as exc:
            return normalized_engine_result(
                engine="clamav",
                available=True,
                status="error",
                findings=findings,
                raw=raw,
                error=str(exc),
            )
