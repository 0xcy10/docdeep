# Release Notes

## Packaging

DocDeep can be packaged with PyInstaller using the project spec file:

```bash
pyinstaller docdeep.spec
```

The spec bundles:
- Python application code
- Flask templates
- static assets
- YARA rules

## External Tools

The packaged app still depends on optional external tools being available on the target machine if those features are enabled:
- Java for Tika
- `clamscan` for ClamAV
- `pdfid`, `pdf-parser`, `peepdf` for optional PDF tooling

If they are not installed, the app should continue to run and report those adapters as unavailable.

## Release Checklist

- Test `web`, `gui`, and `cli` modes on a clean machine.
- Confirm log file creation under `instance/docdeep.log`.
- Verify `rules/yara` is bundled.
- Verify scans still work with optional tools disabled.
- Verify settings and diagnostics correctly report missing external tools.
