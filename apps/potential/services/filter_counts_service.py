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

from copy import replace
from datetime import date, datetime

import structlog

from apps.potential.models.enums import FilterCategory, PriorityGroup
from apps.potential.models.list_page import CandidateRow
from apps.potential.repositories.protocols import (
    ContactActiveIdsReader,
    EventBulkReader,
)
from apps.potential.services.track_state.filter_predicates import matches_filter
from apps.potential.services.track_state.fold import fold_card_states
from apps.potential.services.track_state.fresh_cycle import compute_is_fresh_cycle
from apps.potential.services.track_state.priority import compute_priority_group
from libs.core.timezone import business_today

logger = structlog.get_logger(__name__)

_EPOCH = datetime(2000, 1, 1)
_DUMMY_SORT: tuple[int, int, float, int] = (0, 0, 0.0, 0)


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
        id_to_program = await self._reader.get_active_ids(telegram_id)
        if not id_to_program:
            return dict.fromkeys(FilterCategory, 0)

        ids = list(id_to_program)
        events_by_id = await self._events.get_batch_for_contacts(ids)
        now: date = business_today()
        counts: dict[FilterCategory, int] = dict.fromkeys(FilterCategory, 0)

        for cid in ids:
            events = events_by_id.get(cid, [])
            # Narrow per-contact guard mirrors ListPageService._safe_build_candidate_row
            # (Bug 4) so the counts stay consistent with the list: one corrupt-date
            # contact is skipped + logged, never blowing up the whole count. The
            # matches_filter loop stays OUTSIDE the try — it runs on a built row, so
            # any error there is a genuine bug and must propagate.
            try:
                f = fold_card_states(events, now=now)
                is_fresh = compute_is_fresh_cycle(events)
                base = CandidateRow(
                    id=cid,
                    name=None,
                    pipeline_added_at=_EPOCH,
                    period=f.period,
                    coke=f.coke,
                    track_c=f.track_c,
                    track_d=f.track_d,
                    final=f.final,
                    card_mode=f.mode,
                    priority_group=PriorityGroup.IDLE,
                    sort_key=_DUMMY_SORT,
                    is_fresh_cycle=is_fresh,
                    analyses=f.analyses,
                    doctor_1st=f.doctor_1st,
                    doctor_2nd=f.doctor_2nd,
                    treatment=f.treatment,
                )
                row = replace(base, priority_group=compute_priority_group(base))
            except (ValueError, KeyError):
                logger.exception("candidate_fold_failed", contact_id=cid)
                continue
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
