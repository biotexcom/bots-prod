"""ListPageService contract tests -- single-flow fetch_page (Phase S63).

Post-S63 contract: the service takes only `reader` + `events`. It runs
`get_page` once (total = len(rows)), bulk-fetches + folds events once, and
computes per-category counts inline unless the caller preloads them. It never
calls `count_active` or any `FilterCountsReader`.
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import CardMode, EventType, FilterCategory
from potential.models.list_page import ContactRow
from potential.models.period_enums import PeriodKind
from potential.services.list_service import ListPageService


def _contact_row(i: int) -> ContactRow:
    return ContactRow(id=i, name=f"C{i}", pipeline_added_at=datetime(2026, 4, 1))


def _pipeline_event(contact_id: int) -> CandidateEvent:
    return CandidateEvent(
        id=contact_id * 1000,
        contact_id=contact_id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={"disposition": "wants_program"},
        created_at=datetime(2026, 4, 1, tzinfo=UTC),
        created_by=8600100901,
    )


@pytest.fixture
def fake_reader() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_events() -> AsyncMock:
    return AsyncMock()


async def test_empty_list_returns_empty_page(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    assert page.rows == ()
    assert page.page == 1
    assert page.total_pages == 0
    assert page.total == 0
    assert page.total_unfiltered is None


async def test_rows_fully_populated(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = [
        ContactRow(id=42, name="Маша", pipeline_added_at=datetime(2026, 4, 21)),
    ]
    fake_events.get_batch_for_contacts.return_value = {42: []}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    assert len(page.rows) == 1
    row = page.rows[0]
    assert row.id == 42
    assert row.name == "Маша"
    assert row.period.kind == PeriodKind.EMPTY
    assert row.card_mode == CardMode.NORMAL


async def test_fetch_page_no_counts_does_not_call_counts_reader_or_count_active(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    await svc.fetch_page(1, filter_=None, page=1)

    fake_reader.get_page.assert_awaited_once()
    fake_reader.count_active.assert_not_awaited()
    fake_events.get_batch_for_contacts.assert_not_awaited()  # no rows → skip batch


async def test_events_batch_fetched_when_rows_present(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = [
        ContactRow(id=1, name="A", pipeline_added_at=datetime(2026, 4, 1)),
        ContactRow(id=2, name="B", pipeline_added_at=datetime(2026, 4, 2)),
    ]
    fake_events.get_batch_for_contacts.return_value = {1: [], 2: []}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    await svc.fetch_page(1, filter_=None, page=1)

    fake_events.get_batch_for_contacts.assert_awaited_once_with([1, 2])


async def test_total_unfiltered_equals_row_count_when_filter_active(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    """S63: total_unfiltered = len(all active rows), not a separate COUNT(*)."""
    rows = [_contact_row(i) for i in range(1, 48)]  # 47 active rows
    fake_reader.get_page.return_value = rows
    fake_events.get_batch_for_contacts.return_value = {r.id: [] for r in rows}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page_data = await svc.fetch_page(
        1,
        filter_=FilterCategory.NEW,
        page=1,
    )

    assert page_data.total_unfiltered == 47
    fake_reader.count_active.assert_not_awaited()


async def test_counts_computed_inline_from_rows_when_not_preloaded(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    rows = [_contact_row(1)]
    fake_reader.get_page.return_value = rows
    fake_events.get_batch_for_contacts.return_value = {1: [_pipeline_event(1)]}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page_data = await svc.fetch_page(1, filter_=None, page=1)

    assert set(page_data.counts) == set(FilterCategory)  # every category keyed
    assert all(isinstance(v, int) for v in page_data.counts.values())


async def test_preloaded_counts_passed_through(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_events.get_batch_for_contacts.return_value = {}
    preloaded = dict.fromkeys(FilterCategory, 0)
    preloaded[FilterCategory.NEW] = 5

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page_data = await svc.fetch_page(1, filter_=None, page=1, counts=preloaded)

    assert page_data.counts is preloaded


async def test_filter_excludes_non_matching_rows(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    """PERIOD filter: a NEW row (all-empty tracks) must NOT match."""
    fake_reader.get_page.return_value = [
        ContactRow(id=1, name="A", pipeline_added_at=datetime(2026, 4, 1)),
    ]
    fake_events.get_batch_for_contacts.return_value = {1: []}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(
        1,
        filter_=FilterCategory.TRACK_A,
        page=1,
    )

    assert page.rows == ()
    assert page.total == 0
    assert page.total_unfiltered == 1


async def test_page_clamped_when_filter_shrinks_set(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    """PM-S7-3: page=99 with 1 matching row -> clamped to page=1."""
    fake_reader.get_page.return_value = [
        ContactRow(id=1, name="A", pipeline_added_at=datetime(2026, 4, 1)),
    ]
    fake_events.get_batch_for_contacts.return_value = {1: [_pipeline_event(1)]}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(
        1,
        filter_=FilterCategory.NEW,
        page=99,
    )

    assert page.page == 1  # clamped
    assert len(page.rows) == 1
