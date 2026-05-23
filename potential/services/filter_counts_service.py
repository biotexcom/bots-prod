"""FilterCountsService — fold all active contacts' events once, count per category.

Phase S7. Two queries total (PM-S7-8):
  1. ContactActiveIdsReader.get_active_ids — small SELECT.
  2. EventBulkReader.get_batch_for_contacts — single bulk fetch (= ANY).

Then folds in-process via compute_period/coke/b/c + compute_finality + compute_card_mode
(reused S2/S4/S5/S6 pure functions) and dispatches to filter_predicates.matches_filter.

No caching — `potential-list-ui.md` § "Пересчёт счётчиков фильтра" mandates
fresh-on-click (PM-S7-2).

Architectural note (Skill #4 layered): reader-style service — pure data
aggregation, no business rules, no side effects. Sits between repository
(single-table SQL) and orchestration service (transactional writes).
Consumed by both ListPageService and filter-menu handlers.
"""

from __future__ import annotations

from datetime import date, datetime

import structlog

from libs.common.time import business_today
from potential.models.enums import FilterCategory, PriorityGroup
from potential.models.list_page import CandidateRow
from potential.repositories.protocols import (
    ContactActiveIdsReader,
    EventBulkReader,
)
from potential.services.track_state import (
    compute_card_mode,
    compute_coke,
    compute_finality,
    compute_period,
    compute_track_b,
    compute_track_c,
    compute_track_d,
)
from potential.services.track_state.filter_predicates import matches_filter
from potential.services.track_state.fresh_cycle import compute_is_fresh_cycle
from potential.services.track_state.priority import compute_priority_group

logger = structlog.get_logger(__name__)


class FilterCountsService:
    __slots__ = ("_events", "_reader")

    def __init__(
        self,
        *,
        reader: ContactActiveIdsReader,
        events: EventBulkReader,
    ) -> None:
        self._reader = reader
        self._events = events

    async def compute_counts(
        self,
        telegram_id: int,
    ) -> dict[FilterCategory, int]:
        ids = await self._reader.get_active_ids(telegram_id)
        if not ids:
            return dict.fromkeys(FilterCategory, 0)

        events_by_id = await self._events.get_batch_for_contacts(ids)
        now: date = business_today()
        counts: dict[FilterCategory, int] = dict.fromkeys(FilterCategory, 0)

        _epoch = datetime(2000, 1, 1)
        _dummy_sort: tuple[int, int, float, int] = (0, 0, 0.0, 0)
        for cid in ids:
            events = events_by_id.get(cid, [])
            period = compute_period(events, now=now)
            coke = compute_coke(events, now=now)
            track_b = compute_track_b(events, now=now)
            track_c = compute_track_c(events, now=now)
            track_d = compute_track_d(events)
            final = compute_finality(events)
            mode = compute_card_mode(events, (period, coke, track_b, track_c), final)
            is_fresh = compute_is_fresh_cycle(events)
            row = CandidateRow(
                id=cid,
                name=None,
                pipeline_added_at=_epoch,
                period=period,
                coke=coke,
                track_b=track_b,
                track_c=track_c,
                track_d=track_d,
                final=final,
                card_mode=mode,
                priority_group=PriorityGroup.IDLE,
                sort_key=_dummy_sort,
                is_fresh_cycle=is_fresh,
            )
            row = CandidateRow(
                id=row.id,
                name=row.name,
                pipeline_added_at=row.pipeline_added_at,
                period=row.period,
                coke=row.coke,
                track_b=row.track_b,
                track_c=row.track_c,
                track_d=row.track_d,
                final=row.final,
                card_mode=row.card_mode,
                priority_group=compute_priority_group(row),
                sort_key=row.sort_key,
                is_fresh_cycle=row.is_fresh_cycle,
            )
            for cat in FilterCategory:
                if matches_filter(cat, row):
                    counts[cat] += 1

        logger.debug(
            "filter_counts_computed",
            telegram_id=telegram_id,
            active=len(ids),
            counts={c.value: n for c, n in counts.items() if n > 0},
        )
        return counts
