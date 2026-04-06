from __future__ import annotations

import argparse
from pathlib import Path

import cli as cli_module
from app import create_app
from app.config import Config
from core.logging_config import configure_logging


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="docdeep",
        description="DocDeep unified local command launcher",
    )
    sub = parser.add_subparsers(dest="mode", required=True)

    cli_parser = sub.add_parser("cli", help="Command-line scanning mode")
    cli_sub = cli_parser.add_subparsers(dest="cli_command", required=False)

    cli_scan = cli_sub.add_parser("scan", help="Scan one file")
    cli_scan.add_argument("file")
    cli_scan.add_argument("--json-out")
    cli_scan.add_argument("--no-store", action="store_true")

    cli_bulk = cli_sub.add_parser("bulk", help="Scan directory recursively")
    cli_bulk.add_argument("-t", "--target-dir", required=True)
    cli_bulk.add_argument("--json-dir")
    cli_bulk.add_argument("--no-store", action="store_true")

    web_parser = sub.add_parser("web", help="Run browser server")
    web_parser.add_argument("-host", "--host", default="127.0.0.1")
    web_parser.add_argument("-port", "--port", type=int, default=5000)
    web_parser.add_argument("-t", "--target-dir", help="Bulk scan this directory offline before server start")
    web_parser.add_argument("--no-store-targets", action="store_true")

    sub.add_parser("gui", help="Run PyQt desktop UI")

    return parser


def main(argv: list[str] | None = None) -> int:
    configure_logging(Config.LOG_FILE)
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.mode == "cli":
        return _run_cli(args, parser)
    if args.mode == "web":
        return _run_web(args)
    if args.mode == "gui":
        import gui_pyqt

        return gui_pyqt.main()
    return 1


def _run_cli(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if not getattr(args, "cli_command", None):
        print("docdeep cli requires a subcommand: scan or bulk")
        parser.print_help()
        return 2

    if args.cli_command == "scan":
        return cli_module.main(
            [
                "scan",
                args.file,
                *(["--json-out", args.json_out] if args.json_out else []),
                *(["--no-store"] if args.no_store else []),
            ]
        )

    if args.cli_command == "bulk":
        return cli_module.main(
            [
                "bulk",
                "-t",
                args.target_dir,
                *(["--json-dir", args.json_dir] if args.json_dir else []),
                *(["--no-store"] if args.no_store else []),
            ]
        )

    return 1


def _run_web(args: argparse.Namespace) -> int:
    app = create_app()

    if args.target_dir:
        target = Path(args.target_dir).expanduser().resolve()
        if not target.exists() or not target.is_dir():
            print(f"Error: target directory not found: {target}")
            return 2

        with app.app_context():
            summaries = cli_module.scan_directory(
                app,
                target,
                store=not args.no_store_targets,
                json_dir=None,
            )
        print(f"Offline pre-scan complete: {len(summaries)} file(s)")

    app.run(host=args.host, port=args.port, debug=False, use_reloader=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
