"""ListPageService -- post-fold filter + paginated rows.

Phase S7+S22: filter is applied AFTER folding tracks (not in SQL —
predicates are event-fold derived, not column-comparable). Pipeline:
  1. fetch ALL active rows + total (parallel); counts precomputed or fetched.
  2. bulk-fetch events, fold tracks for every row.
  3. base sort by group-then-priority.
  4. apply filter predicate post-fold.
  4a. filter-aware re-sort by sub-group + date (§8/§11).
  4b. compute sub-filter counts for multi-icon categories (§14).
  4c. apply sub-filter narrowing (§14).
  4d. apply search_query narrowing (callers pass filter_=None).
  5. paginate filtered list (PAGE_SIZE).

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
from potential.models.enums import FilterCategory, PriorityGroup, SubFilterKind
from potential.models.list_page import CandidateRow, ContactRow, ListPageData
from potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
)
from potential.services.protocols import FilterCountsReader
from potential.services.track_state import (
    compute_card_mode,
    compute_coke,
    compute_finality,
    compute_period,
    compute_track_b,
    compute_track_c,
    compute_track_d,
)
from potential.services.track_state.filter_predicates import (
    CATEGORY_SUBS,
    compute_sub_counts,
    matches_filter,
    matches_sub_filter,
)
from potential.services.track_state.fresh_cycle import compute_is_fresh_cycle
from potential.services.track_state.priority import compute_priority_group
from potential.services.track_state.sort_key import (
    compute_filtered_sort_key,
    compute_sort_key,
)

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
        sub_filter: SubFilterKind | None = None,
        counts: dict[FilterCategory, int] | None = None,
    ) -> ListPageData:
        if sub_filter and search_query:
            raise ValueError("sub_filter and search_query are mutually exclusive")
        # 1. Parallel: full unfiltered rows + (optional) per-category counts + total.
        if counts is not None:
            all_contact_rows, total_unfiltered = await asyncio.gather(
                self._reader.get_page(
                    telegram_id,
                    filter_=None,
                    offset=0,
                    limit=_UNFILTERED_LIMIT,
                ),
                self._reader.count_active(telegram_id),
            )
        else:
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
            all_contact_rows = rows_task.result()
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

        # PM-S11-5 + spec §1.6: stable group-then-priority sort as base order.
        # When filter is active, §8/§11 re-sort by sub-group + date below.
        all_rows.sort(key=lambda r: r.sort_key)

        # 4. Apply filter predicate post-fold.
        if filter_ is not None:
            filtered = [
                r
                for r in all_rows
                if matches_filter(
                    filter_,
                    period=r.period,
                    coke=r.coke,
                    track_b=r.track_b,
                    track_c=r.track_c,
                    track_d=r.track_d,
                    final=r.final,
                    mode=r.card_mode,
                    is_fresh_cycle=r.is_fresh_cycle,
                )
            ]
            filtered.sort(
                key=lambda r: compute_filtered_sort_key(r, filter_, now),
            )
        else:
            filtered = all_rows

        # 4a. Compute sub-filter counts for multi-icon categories (S22d §14).
        sub_counts: dict[SubFilterKind, int] | None = None
        if filter_ is not None and filter_ in CATEGORY_SUBS:
            sub_counts = compute_sub_counts(filtered, filter_)

        # 4b. Apply sub_filter narrowing (S22d §14).
        if sub_filter is not None:
            filtered = [r for r in filtered if matches_sub_filter(sub_filter, r)]

        # 4c. Apply search_query post-fold (mutually exclusive with filter).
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
            total_unfiltered=(
                total_unfiltered if filter_ is not None or search_query else None
            ),
            prev_neighbour_row=prev_neighbour,
            next_neighbour_row=next_neighbour,
            search_query=search_query,
            sub_filter=sub_filter,
            sub_counts=sub_counts,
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
        period = compute_period(events, now=now)
        coke = compute_coke(events, now=now)
        track_b = compute_track_b(events, now=now)
        track_c = compute_track_c(events, now=now)
        track_d = compute_track_d(events)
        final = compute_finality(events)
        mode = compute_card_mode(events, (period, coke, track_b, track_c), final)
        is_fresh = compute_is_fresh_cycle(events)
        base = CandidateRow(
            id=contact.id,
            name=contact.name,
            pipeline_added_at=contact.pipeline_added_at,
            period=period,
            coke=coke,
            track_b=track_b,
            track_c=track_c,
            final=final,
            card_mode=mode,
            priority_group=PriorityGroup.NEW,
            sort_key=(0, 0, 0.0, 0),
            track_d=track_d,
            is_fresh_cycle=is_fresh,
        )
        group = compute_priority_group(base)
        with_group = copy.replace(base, priority_group=group)
        sk = compute_sort_key(with_group, now)
        return copy.replace(with_group, sort_key=sk)
