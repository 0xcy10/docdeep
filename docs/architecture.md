# DocDeep Architecture

## Overview
DocDeep is a Flask application for scanning suspicious PDF and Office documents on the local machine. It uses modular analyzers and builds a normalized report with score, verdict, confidence, and supporting reasons.

The same scan core is exposed through three local interfaces:
- Browser full UI (`/`)
- Browser lite UI (`/lite`)
- CLI (`cli.py`)
- PyQt desktop GUI (`gui_pyqt.py`)

## Core Layers
1. Web layer (`app/routes`)
- `pages.py`: server-rendered UI pages.
- `api.py`: scan start/status and report API endpoints.
- `exports.py`: JSON and HTML report exports.

2. Orchestration layer (`app/services/scan_orchestrator.py`)
- Accepts uploaded file.
- Performs basic file checks and hash generation.
- Runs analyzers by type.
- Extracts metadata and IOCs.
- Executes scoring.
- Persists report to SQLite.
- Publishes live task status for polling.

3. Analyzer layer (`app/analyzers`)
- `pdf_analyzer.py`: marker-based PDF risk detection and optional external adapter wrappers.
- `office_analyzer.py`: oletools-based macro and OOXML relationship inspection.
- `yara_analyzer.py`: rule-based matching abstraction.
- `clamav_analyzer.py`: local ClamAV adapter.
- `tika_adapter.py`: metadata/text extraction adapter.

4. Intelligence layer (`app/services`)
- `ioc_service.py`: IOC extraction from combined text and findings.
- `scoring.py`: weighted capped scoring model.
- `report_service.py`: normalized report schema builder.
- `availability_service.py`: tool/runtime capability checks.

5. Persistence layer
- SQLite via Flask-SQLAlchemy (`ScanResult` table).
- Stores report JSON and summary fields for history filtering.

## Execution Flow
1. User uploads a supported file from Home.
2. API creates a background task and returns a task id.
3. Client polls task status until completion.
4. Orchestrator stores normalized report.
5. Result page renders the scan output.
6. User exports JSON or HTML report.

## Reliability Controls
- Every analyzer returns a normalized result object.
- Analyzer errors are captured, not raised to crash the full scan.
- Optional engines degrade gracefully with `not_configured` state.
- File uploads are sanitized and only supported extensions are accepted.
