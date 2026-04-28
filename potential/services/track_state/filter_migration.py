"""Phase S11 — defensive parser for Redis-persisted filter values.

PM-S11-9: old 10-value strings live in `pot:session:*` after deploy.
Bare `FilterCategory(raw)` raises `ValueError` and crashes the handler.
This parser maps via spec §9.4 table or returns `None` (caller's fallback).

PM-S11-16: every legacy normalisation logs WARNING so silent drift on
future enum changes is visible in production logs.
"""

from __future__ import annotations

from typing import Final

import structlog

from potential.models.enums import FilterCategory

logger = structlog.get_logger(__name__)

_LEGACY_TO_NEW: Final[dict[str, FilterCategory | None]] = {
    "today": FilterCategory.TODAY_INBOX,
    "overdue": FilterCategory.TODAY_INBOX,
    "new": FilterCategory.TODAY_INBOX,
    "waiting_period": FilterCategory.PERIOD,
    "coke": FilterCategory.PERIOD,
    "other": None,
    "rejected": FilterCategory.FINALS,
    "not_joined": FilterCategory.FINALS,
}

_CURRENT_VALUES: Final[frozenset[str]] = frozenset(c.value for c in FilterCategory)


def parse_filter_or_default(raw: str | None) -> FilterCategory | None:
    if not raw:
        return None
    if raw in _CURRENT_VALUES:
        return FilterCategory(raw)
    if raw in _LEGACY_TO_NEW:
        mapped = _LEGACY_TO_NEW[raw]
        logger.info(
            "filter_legacy_value_migrated",
            raw=raw,
            mapped_to=mapped.value if mapped else None,
        )
        return mapped
    logger.warning("filter_legacy_value_normalised", raw=raw)
    return None
