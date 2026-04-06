from __future__ import annotations

from pathlib import Path

from .base import BaseAnalyzer, normalized_engine_result


class YaraAnalyzer(BaseAnalyzer):
    name = "yara"

    def __init__(self, rules_path: Path):
        self.rules_path = rules_path

    def analyze(self, file_path: Path, context: dict | None = None) -> dict:
        findings: list[dict] = []
        raw: dict = {"matches": []}
        try:
            import yara  # type: ignore
        except Exception:
            return normalized_engine_result(
                engine="yara",
                available=False,
                status="not_configured",
                findings=[],
                raw=raw,
            )

        if not self.rules_path.exists():
            return normalized_engine_result(
                engine="yara",
                available=False,
                status="not_configured",
                findings=[],
                raw={"reason": f"rules path not found: {self.rules_path}"},
            )

        try:
            rule_files = sorted(self.rules_path.glob("*.yar")) + sorted(
                self.rules_path.glob("*.yara")
            )
            if not rule_files:
                return normalized_engine_result(
                    engine="yara",
                    available=True,
                    status="ok",
                    findings=[],
                    raw={"matches": [], "info": "no rules loaded"},
                )

            file_map = {rf.stem: str(rf) for rf in rule_files}
            rules = yara.compile(filepaths=file_map)
            matches = rules.match(str(file_path), timeout=30)
            for match in matches:
                raw_match = {
                    "rule": match.rule,
                    "namespace": match.namespace,
                    "tags": list(match.tags),
                    "meta": dict(match.meta),
                }
                raw["matches"].append(raw_match)
                findings.append(
                    {
                        "category": "signature",
                        "type": "yara_match",
                        "severity": "high",
                        "message": f"YARA matched rule: {match.rule}",
                        "rule": match.rule,
                        "tags": list(match.tags),
                    }
                )
            return normalized_engine_result(
                engine="yara",
                available=True,
                status="ok",
                findings=findings,
                raw=raw,
            )
        except Exception as exc:
            return normalized_engine_result(
                engine="yara",
                available=True,
                status="error",
                findings=findings,
                raw=raw,
                error=str(exc),
            )
