"""ListPageService -- parallel page + counts + batch events fetch.

Architecture §5.5. Never cache (counts stay fresh), 3 queries max parallelized:
page rows + counts + total via asyncio.TaskGroup, then 1 follow-up (events batch)
only if rows is non-empty.
"""

from __future__ import annotations

import asyncio
import math

import structlog

from libs.common.time import business_today
from potential.common.constants import PAGE_SIZE
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import FilterCategory
from potential.models.list_page import CandidateRow, ContactRow, ListPageData
from potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
)
from potential.services.track_state import (
    compute_card_mode,
    compute_finality,
    compute_track_a,
    compute_track_b,
    compute_track_c,
)

logger = structlog.get_logger(__name__)


class ListPageService:
    __slots__ = ("_reader", "_events")

    def __init__(
        self,
        *,
        reader: ContactPotentialReader,
        events: EventBulkReader,
    ) -> None:
        self._reader = reader
        self._events = events

    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        page: int,
    ) -> ListPageData:
        offset = (page - 1) * PAGE_SIZE
        async with asyncio.TaskGroup() as tg:
            rows_task = tg.create_task(
                self._reader.get_page(
                    telegram_id,
                    filter_=filter_,
                    offset=offset,
                    limit=PAGE_SIZE,
                ),
                name=f"pot-list-rows-{telegram_id}",
            )
            counts_task = tg.create_task(
                self._reader.get_filter_counts(telegram_id),
                name=f"pot-list-counts-{telegram_id}",
            )
            total_task = tg.create_task(
                self._reader.count_active(telegram_id),
                name=f"pot-list-total-{telegram_id}",
            )

        contact_rows: list[ContactRow] = rows_task.result()
        counts = counts_task.result()
        total = total_task.result()

        events_by_id: dict[int, list[CandidateEvent]] = {}
        if contact_rows:
            events_by_id = await self._events.get_batch_for_contacts(
                [r.id for r in contact_rows],
            )

        now = business_today()
        rows = tuple(
            self._build_candidate_row(cr, events_by_id.get(cr.id, []), now=now)
            for cr in contact_rows
        )

        total_pages = math.ceil(total / PAGE_SIZE) if total else 0

        logger.debug(
            "list_rendered",
            telegram_id=telegram_id,
            page=page,
            filter=filter_.value if filter_ else None,
            total=total,
            rows_count=len(contact_rows),
        )

        return ListPageData(
            rows=rows,
            page=page,
            total_pages=total_pages,
            total=total,
            filter=filter_,
            counts=counts,
        )

    @staticmethod
    def _build_candidate_row(
        contact: ContactRow,
        events: list[CandidateEvent],
        *,
        now,  # type: ignore[no-untyped-def]  -- date
    ) -> CandidateRow:
        track_a = compute_track_a(events, now=now)
        track_b = compute_track_b(events, now=now)
        track_c = compute_track_c(events, now=now)
        final = compute_finality(events)
        mode = compute_card_mode(events, (track_a, track_b, track_c), final)
        return CandidateRow(
            id=contact.id,
            name=contact.name,
            track_a=track_a,
            track_b=track_b,
            track_c=track_c,
            final=final,
            card_mode=mode,
        )
