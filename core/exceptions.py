from __future__ import annotations


class ScanCancelledError(RuntimeError):
    """Raised when a running scan is cancelled by the caller."""
