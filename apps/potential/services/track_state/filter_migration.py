"""Phase S18b — defensive parser for Redis-persisted filter values.

Old values live in `pot:session:*` after deploy. This parser maps
via the legacy table or returns None (caller's fallback).
"""

from __future__ import annotations

from typing import Final

import structlog

from apps.potential.models.enums import FilterCategory, SubFilterKind

logger = structlog.get_logger(__name__)

_LEGACY_TO_NEW: Final[dict[str, FilterCategory | None]] = {
    # S11 era (5 categories)
    "today_inbox": None,
    "period": FilterCategory.TRACK_A,
    "analyses": FilterCategory.TRACK_B,
    "finals": None,
    # Pre-S11 era (10 categories)
    "today": None,
    "overdue": None,
    "new": FilterCategory.NEW,
    "waiting_period": FilterCategory.TRACK_A,
    "coke": FilterCategory.TRACK_A,
    "other": FilterCategory.TRACK_C,
    "rejected": None,
    "not_joined": None,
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


def parse_sub_filter_or_default(raw: str | None) -> SubFilterKind | None:
    if not raw:
        return None
    try:
        return SubFilterKind(raw)
    except ValueError:
        logger.warning("sub_filter_unknown_value", raw=raw)
        return None
