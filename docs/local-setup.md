# Local Setup

## Prerequisites
- Python 3.11+
- Virtual environment tooling
- Optional: Java runtime for Apache Tika integration
- Optional: `clamscan` for ClamAV adapter

## Install
Linux/macOS:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Windows PowerShell:
```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

## Run
```bash
python docdeep.py web -host 127.0.0.1 -port 5000
```
Open `http://127.0.0.1:5000`.

Launcher options:
- Linux/macOS: `./docdeep web`
- Windows: `docdeep.bat web`
- Direct cross-platform entry: `python docdeep.py web`

Browser lite mode is available at `http://127.0.0.1:5000/lite`.

## CLI Mode
```bash
python docdeep.py cli scan ./path/to/document.pdf --json-out ./sample_reports/report.json
```

```bash
python docdeep.py cli bulk -t ./offline_samples --json-dir ./sample_reports/bulk
```

## PyQt Desktop Mode
```bash
pip install -r requirements.txt
python docdeep.py gui
```

## Optional Tooling
- `oletools`: install via `pip` (already in requirements).
- `yara-python`: install via `pip` (already in requirements). On Windows this is the preferred YARA path for DocDeep because the app uses the Python package directly.
- `tika`: requires Java runtime locally. Set `ENABLE_TIKA=true` in `.env` when configured.
- `clamscan`: install locally and ensure the executable is on `PATH`.
- `pdfid`, `pdf-parser`, `peepdf`: only needed if `ENABLE_PDF_OPTIONAL_TOOLS=true`.

## Shared Requirements File
- `requirements.txt` is intended to be used on Linux, macOS, and Windows.
- It installs Python dependencies only.
- External runtimes and binaries are separate per-OS setup work.
- If a package or binary is not available on your machine, keep the related optional feature disabled until it is configured.

## Windows Notes
- Start with `ENABLE_TIKA=false`, `ENABLE_CLAMAV=false`, and `ENABLE_PDF_OPTIONAL_TOOLS=false` until each dependency is verified on your machine.
- `PyQt6`, Flask, and SQLite are the least risky parts of the stack on Windows.
- `yara-python` is part of the normal Python dependency set and is more straightforward on Windows than the external PDF triage tools.
- `tika` needs Java configured correctly.
- `clamscan` and optional PDF tools depend on separate native or third-party installs and may not be present on a default Windows system.
- If optional binaries are missing, DocDeep marks those adapters as not configured rather than failing the whole scan.

## Testing
```bash
pytest -q
```
