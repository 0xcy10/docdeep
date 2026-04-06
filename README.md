# DocDeep

DocDeep is a local document scanner for analyzing suspicious PDF and Office files.

It performs first-pass analysis by combining multiple lightweight checks and extracting indicators to produce a clear, explainable report with a score and supporting reasons.

## Overview
DocDeep is designed for:
- quick inspection of potentially unsafe documents
- understanding common document-based threats
- learning how analysis pipelines work in practice

It is **not a replacement for antivirus or sandbox systems**, but a local tool for initial analysis and learning.

## Key Features
- Fully local scanning (no file leaves your machine)
- Multi-engine analysis with normalized output
- Explainable scoring (verdict + confidence + reasons)
- JSON and HTML report exports

### Analysis Coverage
- **PDF analysis**: JavaScript, OpenAction, Launch, embedded files, object streams, encryption indicators
- **Office analysis**: macros, auto-exec patterns, suspicious VBA, DDE, external relationships
- **Basic checks**: entropy, hashes, MIME/extension validation
- **IOC extraction**: URLs, domains, IPs, emails, command patterns

### Optional Integrations
- Apache Tika (metadata & text extraction)
- ClamAV (`clamscan`)
- YARA rules engine
- Optional PDF tools (`pdfid`, `pdf-parser`, `peepdf`)

## Interfaces
- Web dashboard (Flask)
- Desktop GUI (PyQt)
- CLI workflow

## Architecture
- Flask app factory + Blueprints
- Modular analyzers with unified result schema
- Background scan orchestration
- SQLite storage for scan history
- Lightweight frontend (Jinja + Alpine.js)

## Limitations
- Not a guaranteed malware detector
- May produce false positives or negatives
- Optional engines require manual setup

## Local Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python docdeep.py web -host 127.0.0.1 -port 5000
python docdeep.py web -host 127.0.0.1 -port 5000
