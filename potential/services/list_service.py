"""ListPageService -- post-fold filter + paginated rows.

Phase S7: filter is applied AFTER folding tracks (not in SQL — predicates
are event-fold derived, not column-comparable). Plan:
  1. fetch ALL active rows (bounded ~100 per trainee per spec).
  2. fetch counts via FilterCountsReader (live-on-click, no cache).
  3. fetch total via count_active.
  4. fold tracks for every row.
  5. apply filter predicate post-fold.
  6. paginate filtered list (PAGE_SIZE).

Page clamping (PM-S7-3): if requested page exceeds total_pages after filter
shrinks the set, clamp to the last available page and log INFO.
"""

from __future__ import annotations

import asyncio
import copy
import math
from datetime import date

import structlog

from libs.common.time import business_today
from potential.common.constants import PAGE_SIZE
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import FilterCategory, PriorityGroup
from potential.models.list_page import CandidateRow, ContactRow, ListPageData
from potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
)
from potential.services.protocols import FilterCountsReader
from potential.services.track_state import (
    compute_card_mode,
    compute_finality,
    compute_track_a,
    compute_track_b,
    compute_track_c,
    compute_track_d,
)
from potential.services.track_state.filter_predicates import matches_filter
from potential.services.track_state.priority import compute_priority_group
from potential.services.track_state.sort_key import compute_sort_key

logger = structlog.get_logger(__name__)

# Upper bound for the unfiltered SQL pull. Per potential-list-ui.md ≤ 100
# active contacts per trainee. 10000 leaves headroom and still matches a
# plain LIMIT clause; the partial index covers the predicate.
_UNFILTERED_LIMIT = 10_000


class ListPageService:
    __slots__ = ("_counts_reader", "_events", "_reader")

    def __init__(
        self,
        *,
        reader: ContactPotentialReader,
        events: EventBulkReader,
        counts_reader: FilterCountsReader,
    ) -> None:
        self._reader = reader
        self._events = events
        self._counts_reader = counts_reader

    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        page: int,
        search_query: str | None = None,
    ) -> ListPageData:
        # 1. Parallel: full unfiltered rows + per-category counts + total.
        async with asyncio.TaskGroup() as tg:
            rows_task = tg.create_task(
                self._reader.get_page(
                    telegram_id,
                    filter_=None,
                    offset=0,
                    limit=_UNFILTERED_LIMIT,
                ),
                name=f"pot-list-rows-{telegram_id}",
            )
            counts_task = tg.create_task(
                self._counts_reader.compute_counts(telegram_id),
                name=f"pot-list-counts-{telegram_id}",
            )
            total_task = tg.create_task(
                self._reader.count_active(telegram_id),
                name=f"pot-list-total-{telegram_id}",
            )

        all_contact_rows: list[ContactRow] = rows_task.result()
        counts = counts_task.result()
        total_unfiltered = total_task.result()

        # 2. Bulk-fetch events once (post-fold filter needs them all).
        events_by_id: dict[int, list[CandidateEvent]] = {}
        if all_contact_rows:
            events_by_id = await self._events.get_batch_for_contacts(
                [r.id for r in all_contact_rows],
            )

        # 3. Fold every row.
        now: date = business_today()
        all_rows: list[CandidateRow] = [
            self._build_candidate_row(cr, events_by_id.get(cr.id, []), now=now)
            for cr in all_contact_rows
        ]

        # PM-S11-5 + spec §1.6: stable group-then-priority sort BEFORE filter.
        # Filter narrows the slice but never reorders within group.
        all_rows.sort(key=lambda r: r.sort_key)

        # 4. Apply filter predicate post-fold.
        if filter_ is not None:
            filtered = [
                r
                for r in all_rows
                if matches_filter(
                    filter_,
                    track_a=r.track_a,
                    track_b=r.track_b,
                    track_c=r.track_c,
                    track_d=r.track_d,
                    final=r.final,
                    mode=r.card_mode,
                )
            ]
        else:
            filtered = all_rows

        # 4b. Apply search_query post-fold (mutually exclusive with filter).
        if search_query:
            q = search_query.lower()
            filtered = [r for r in filtered if q in (r.name or "").lower()]

        # 5. Paginate filtered rows. Clamp page to a valid range.
        total_filtered = len(filtered)
        total_pages = math.ceil(total_filtered / PAGE_SIZE) if total_filtered else 0
        clamped_page = max(1, min(page, total_pages or 1))
        offset = (clamped_page - 1) * PAGE_SIZE
        page_rows = tuple(filtered[offset : offset + PAGE_SIZE])
        # PM-S11-3: pagination neighbour rows for icon hint on ◀ / ▶.
        prev_idx = offset - 1
        next_idx = offset + PAGE_SIZE
        prev_neighbour = filtered[prev_idx] if 0 <= prev_idx < total_filtered else None
        next_neighbour = filtered[next_idx] if 0 <= next_idx < total_filtered else None

        if clamped_page != page:
            logger.info(
                "list_page_clamped",
                telegram_id=telegram_id,
                requested=page,
                clamped_to=clamped_page,
                filter=filter_.value if filter_ else None,
            )

        logger.debug(
            "list_rendered",
            telegram_id=telegram_id,
            page=clamped_page,
            filter=filter_.value if filter_ else None,
            total_filtered=total_filtered,
            total_unfiltered=total_unfiltered,
            rows_count=len(page_rows),
        )

        return ListPageData(
            rows=page_rows,
            page=clamped_page,
            total_pages=total_pages,
            total=total_filtered,
            filter=filter_,
            counts=counts,
            total_unfiltered=total_unfiltered if filter_ is not None else None,
            prev_neighbour_row=prev_neighbour,
            next_neighbour_row=next_neighbour,
            search_query=search_query,
        )

    @staticmethod
    def _build_candidate_row(
        contact: ContactRow,
        events: list[CandidateEvent],
        *,
        now: date,
    ) -> CandidateRow:
        # Order matters: compute_priority_group reads card_mode + tracks;
        # compute_sort_key reads priority_group. Do NOT collapse into a single
        # CandidateRow(...) call (PM-S11-24).
        track_a = compute_track_a(events, now=now)
        track_b = compute_track_b(events, now=now)
        track_c = compute_track_c(events, now=now)
        track_d = compute_track_d(events)
        final = compute_finality(events)
        mode = compute_card_mode(events, (track_a, track_b, track_c), final)
        base = CandidateRow(
            id=contact.id,
            name=contact.name,
            pipeline_added_at=contact.pipeline_added_at,
            track_a=track_a,
            track_b=track_b,
            track_c=track_c,
            final=final,
            card_mode=mode,
            priority_group=PriorityGroup.NEW,
            sort_key=(0, 0, 0.0, 0),
            track_d=track_d,
        )
        group = compute_priority_group(base)
        with_group = copy.replace(base, priority_group=group)
        sk = compute_sort_key(with_group, now)
        return copy.replace(with_group, sort_key=sk)
