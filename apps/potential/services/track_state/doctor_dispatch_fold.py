"""Shared bits of the SENT_TO_DOCTOR fold branch (ф4) — used by both the
doctor-1st and doctor-2nd folds so the tolerant payload parse lives in ONE place.
"""

from __future__ import annotations

from typing import Any

import structlog

logger = structlog.get_logger(__name__)


def send_id_int(payload: dict[str, Any]) -> int | None:
    """Parse `send_id` off a SENT_TO_DOCTOR payload; garbage/absent → None (never
    a crash — a malformed conveyor payload must not break the card fold)."""
    raw = payload.get("send_id")
    try:
        return int(raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        logger.warning("doctor_event_payload_malformed", raw=str(raw))
        return None
