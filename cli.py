from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from app import create_app
from app.config import Config
from app.services.scan_core import run_deep_scan
from app.utils.files import is_allowed_extension
from core.logging_config import configure_logging
from services.result_repository import save_scan_result


logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="DocDeep local CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    scan_parser = sub.add_parser("scan", help="Run deep scan on a file")
    scan_parser.add_argument("file", help="Path to file")
    scan_parser.add_argument("--json-out", help="Write report JSON to file")
    scan_parser.add_argument("--no-store", action="store_true", help="Do not save scan in SQLite history")

    bulk_parser = sub.add_parser("bulk", help="Run deep scan on a directory recursively")
    bulk_parser.add_argument("-t", "--target-dir", required=True, help="Directory with documents")
    bulk_parser.add_argument("--json-dir", help="Directory to save one JSON report per file")
    bulk_parser.add_argument("--no-store", action="store_true", help="Do not save scans in SQLite history")

    return parser


def main(argv: list[str] | None = None) -> int:
    configure_logging(Config.LOG_FILE)
    print_banner()
    args = build_parser().parse_args(argv)

    if args.command == "scan":
        return run_scan_command(args)
    if args.command == "bulk":
        return run_bulk_command(args)
    return 1


def run_scan_command(args: argparse.Namespace) -> int:
    app = create_app()
    file_path = Path(args.file).expanduser().resolve()

    if not file_path.exists() or not file_path.is_file():
        print(f"Error: file not found: {file_path}")
        return 2

    with app.app_context():
        summary = scan_single_file(
            app,
            file_path,
            store=not args.no_store,
            json_out=Path(args.json_out).expanduser().resolve() if args.json_out else None,
        )

    print_summary(summary)
    return 0


def run_bulk_command(args: argparse.Namespace) -> int:
    app = create_app()
    target_dir = Path(args.target_dir).expanduser().resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        print(f"Error: target directory not found: {target_dir}")
        return 2

    json_dir = Path(args.json_dir).expanduser().resolve() if args.json_dir else None
    with app.app_context():
        summaries = scan_directory(
            app,
            target_dir,
            store=not args.no_store,
            json_dir=json_dir,
        )

    print(f"Bulk scan complete: {len(summaries)} file(s)")
    for item in summaries:
        print(
            f"- {item['file_name']}: verdict={item['verdict']} score={item['score']}"
            + (f" scan_id={item['scan_id']}" if item.get("scan_id") else "")
        )
    return 0


def scan_directory(app, target_dir: Path, store: bool = True, json_dir: Path | None = None) -> list[dict]:
    summaries: list[dict] = []
    if json_dir:
        json_dir.mkdir(parents=True, exist_ok=True)

    allowed = app.config["ALLOWED_EXTENSIONS"]
    for file_path in sorted(target_dir.rglob("*")):
        if not file_path.is_file():
            continue
        if not is_allowed_extension(file_path.name, allowed):
            continue
        json_out = json_dir / f"{file_path.stem}.report.json" if json_dir else None
        summaries.append(scan_single_file(app, file_path, store=store, json_out=json_out))
    return summaries


def scan_single_file(app, file_path: Path, store: bool = True, json_out: Path | None = None) -> dict:
    if not is_allowed_extension(file_path.name, app.config["ALLOWED_EXTENSIONS"]):
        raise ValueError("unsupported extension. Supported: pdf, doc, docx, xls, xlsx, rtf")

    bundle = run_deep_scan(file_path, file_path.name, app.config)
    report = bundle["report"]

    scan_id = None
    if store:
        row = save_scan_result(bundle, report)
        scan_id = row.id

    if json_out:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        logger.info("Wrote CLI JSON report to %s", json_out)

    return {
        "file_name": bundle["file_name"],
        "verdict": report["verdict"],
        "score": report["score"],
        "confidence": report["confidence"],
        "reasons": report.get("reasons", []),
        "scan_id": scan_id,
    }


def print_summary(summary: dict) -> None:
    print(
        f"verdict={summary['verdict']} score={summary['score']} "
        f"confidence={summary['confidence']}"
    )
    for reason in summary.get("reasons", [])[:5]:
        print(f"- {reason}")
    if summary.get("scan_id") is not None:
        print(f"scan_id={summary['scan_id']}")


def print_banner() -> None:
    print(f"{Config.APP_NAME} CLI v{Config.APP_VERSION}")
    print("Powered by Shellax")
    print("-" * 32)


if __name__ == "__main__":
    raise SystemExit(main())
