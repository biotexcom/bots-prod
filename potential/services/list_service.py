"""ListPageService -- post-fold filter + paginated rows.

Phase S7+S22: filter is applied AFTER folding tracks (not in SQL —
predicates are event-fold derived, not column-comparable). Pipeline:
  1. fetch ALL active rows (single SQL); total = len(rows).
  2. bulk-fetch events once for all rows.
  3. fold tracks for every row.
  3a. compute per-category counts inline unless the caller preloads them.
  3b. base sort by group-then-priority.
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

import copy
import math
import time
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
from potential.services.list_cache import ListRowCache
from potential.services.track_state.filter_predicates import (
    CATEGORY_SUBS,
    compute_sub_counts,
    matches_filter,
    matches_sub_filter,
)
from potential.services.track_state.fold import fold_card_states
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
    __slots__ = ("_cache", "_events", "_reader")

    def __init__(
        self,
        *,
        reader: ContactPotentialReader,
        events: EventBulkReader,
        cache: ListRowCache | None = None,
    ) -> None:
        self._reader = reader
        self._events = events
        # DI passes the shared APP-scope cache; tests that omit it get a
        # private instance (transparent — one fold per fetch_page call).
        self._cache = cache if cache is not None else ListRowCache()

    async def _load_folded_rows(self, telegram_id: int) -> list[CandidateRow]:
        """Cached unfiltered folded rows. Miss → fetch + fold + populate.

        The cache is busted on every list-return / tab-return (`invalidate`),
        on 🔄 Обновить, on reassignment, and by the TTL — so a hit is only ever
        served for rapid in-list navigation (pagination / filter / search).
        """
        cached = self._cache.get(telegram_id)
        if cached is not None:
            logger.debug("list_cache_hit", telegram_id=telegram_id, rows=len(cached))
            return cached

        all_contact_rows = await self._reader.get_page(
            telegram_id,
            filter_=None,
            offset=0,
            limit=_UNFILTERED_LIMIT,
        )
        events_by_id: dict[int, list[CandidateEvent]] = {}
        if all_contact_rows:
            events_by_id = await self._events.get_batch_for_contacts(
                [r.id for r in all_contact_rows],
            )
        now: date = business_today()
        rows = [
            row
            for cr in all_contact_rows
            if (
                row := self._safe_build_candidate_row(
                    cr, events_by_id.get(cr.id, []), now=now
                )
            )
            is not None
        ]
        self._cache.set(telegram_id, rows)
        logger.debug("list_cache_miss", telegram_id=telegram_id, rows=len(rows))
        return rows

    async def invalidate(self, telegram_id: int) -> None:
        """Drop this trainee's cached rows — forces a fresh fold + `now` refresh.

        Async for interface uniformity with `fetch_page` and forward-compat with
        an out-of-process (Redis) cache backend.
        """
        self._cache.invalidate(telegram_id)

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

        _t0 = time.perf_counter()
        # 1-3. Cached unfiltered folded rows (one fold per cache miss). `list(...)`
        #      copies so the in-place sort below never mutates the cached order.
        now: date = business_today()
        all_rows: list[CandidateRow] = list(await self._load_folded_rows(telegram_id))
        total_unfiltered = len(all_rows)
        _fold_ms = (time.perf_counter() - _t0) * 1000

        # 3a. Compute per-category counts inline from the folded rows (only when
        #     the caller did not preload them). Same numbers FilterCountsService
        #     would produce — both run matches_filter over the unfiltered set.
        if counts is None:
            counts = self._compute_counts(all_rows)

        # 3b. PM-S11-5 + spec §1.6: stable group-then-priority sort as base order.
        #     When filter is active, §8/§11 re-sort by sub-group + date below.
        all_rows.sort(key=lambda r: r.sort_key)

        # 4. Apply filter predicate post-fold.
        if filter_ is not None:
            filtered = [r for r in all_rows if matches_filter(filter_, r)]
            # 4a. Filter-aware re-sort by sub-group + date (§8/§11).
            filtered.sort(
                key=lambda r: compute_filtered_sort_key(r, filter_, now),
            )
        else:
            filtered = all_rows

        # 4b. Compute sub-filter counts for multi-icon categories (S22d §14).
        sub_counts: dict[SubFilterKind, int] | None = None
        if filter_ is not None and filter_ in CATEGORY_SUBS:
            sub_counts = compute_sub_counts(filtered, filter_)

        # 4c. Apply sub_filter narrowing (S22d §14).
        if sub_filter is not None:
            filtered = [r for r in filtered if matches_sub_filter(sub_filter, r)]

        # 4d. Apply search_query post-fold (mutually exclusive with filter).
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
        logger.info(
            "list_fetch_timing",
            telegram_id=telegram_id,
            rows=total_unfiltered,
            fold_ms=round(_fold_ms, 1),
            total_ms=round((time.perf_counter() - _t0) * 1000, 1),
            filter=filter_.value if filter_ else None,
            page=clamped_page,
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
    def _compute_counts(rows: list[CandidateRow]) -> dict[FilterCategory, int]:
        """Per-category match counts over the unfiltered folded rows.

        Mirrors FilterCountsService.compute_counts — both run matches_filter
        across every category. Kept inline so the service folds events once.
        """
        counts = dict.fromkeys(FilterCategory, 0)
        for row in rows:
            for cat in FilterCategory:
                if matches_filter(cat, row):
                    counts[cat] += 1
        return counts

    @staticmethod
    def _safe_build_candidate_row(
        contact: ContactRow,
        events: list[CandidateEvent],
        *,
        now: date,
    ) -> CandidateRow | None:
        """Fold one contact; skip it (return None) if its stored dates are corrupt.

        A single contact with a malformed (`ValueError` from `parse_iso_date`) or
        absent-required-key (`KeyError`) stage-date payload must not blank the
        whole list. The except is NARROW — genuine bugs (`TypeError`, …) still
        propagate to the error middleware. The skipped contact's id is logged at
        ERROR → `TelegramErrorHandler` forwards it (dedup-suppressed) to the error
        topic so the owner repairs the data by hand; the contact reappears once
        fixed. Data is currently clean on prod+dev (defensive guard).
        """
        try:
            return ListPageService._build_candidate_row(contact, events, now=now)
        except (ValueError, KeyError):
            logger.exception("candidate_fold_failed", contact_id=contact.id)
            return None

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
        f = fold_card_states(events, now=now, program_type=contact.program_type)
        is_fresh = compute_is_fresh_cycle(events)
        base = CandidateRow(
            id=contact.id,
            name=contact.name,
            pipeline_added_at=contact.pipeline_added_at,
            period=f.period,
            coke=f.coke,
            track_c=f.track_c,
            final=f.final,
            card_mode=f.mode,
            priority_group=PriorityGroup.NEW,
            sort_key=(0, 0, 0.0, 0),
            track_d=f.track_d,
            is_fresh_cycle=is_fresh,
            analyses=f.analyses,
            doctor_1st=f.doctor_1st,
            doctor_2nd=f.doctor_2nd,
            treatment=f.treatment,
        )
        group = compute_priority_group(base)
        with_group = copy.replace(base, priority_group=group)
        sk = compute_sort_key(with_group, now)
        return copy.replace(with_group, sort_key=sk)
