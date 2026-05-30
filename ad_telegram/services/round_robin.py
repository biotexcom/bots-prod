"""Round-robin pick — pure strategy (least-recently-assigned, NULLS first)."""

from __future__ import annotations

from datetime import datetime, timezone

from ad_telegram.models.intake import ManagerSeat

_NEVER = datetime.min.replace(tzinfo=timezone.utc)


def pick_least_recently_assigned(seats: list[ManagerSeat]) -> ManagerSeat | None:
    """Pick the seat assigned an ad lead least recently.

    Never-assigned seats (``last_assigned_at is None``) sort first (NULLS
    FIRST), then oldest assignment, then lowest ``telegram_id`` for a
    deterministic tie-break. ``None`` is substituted with a tz-aware minimum so
    every key element is comparable.
    """
    if not seats:
        return None
    return min(
        seats,
        key=lambda s: (s.last_assigned_at or _NEVER, s.telegram_id),
    )
