from __future__ import annotations

from app.services.availability_service import get_engine_availability


def collect_engine_status(config: dict) -> dict:
    """Return dynamic runtime diagnostics for optional engines."""
    return get_engine_availability(config)
