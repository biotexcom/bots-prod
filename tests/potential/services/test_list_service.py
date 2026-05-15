"""ListPageService contract tests -- post-fold filter + FilterCountsReader."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import CardMode, EventType, FilterCategory
from potential.models.list_page import ContactRow
from potential.models.period_enums import PeriodKind
from potential.services.list_service import ListPageService


def _pipeline_event(contact_id: int) -> CandidateEvent:
    return CandidateEvent.model_validate(
        {
            "id": contact_id * 1000,
            "contact_id": contact_id,
            "event_type": EventType.ADDED_TO_PIPELINE.value,
            "payload": {"disposition": "wants_program"},
            "created_at": datetime(2026, 4, 1, tzinfo=UTC),
            "created_by": 8600100901,
        }
    )


@pytest.fixture
def fake_reader() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_events() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_counts() -> AsyncMock:
    return AsyncMock()


def _zero_counts() -> dict[FilterCategory, int]:
    return dict.fromkeys(FilterCategory, 0)


async def test_empty_list_returns_empty_page(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
    fake_counts: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_counts.compute_counts.return_value = _zero_counts()
    fake_reader.count_active.return_value = 0
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(
        reader=fake_reader,
        events=fake_events,
        counts_reader=fake_counts,
    )
    page = await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    assert page.rows == ()
    assert page.page == 1
    assert page.total_pages == 0
    assert page.total == 0
    assert page.total_unfiltered is None


async def test_rows_fully_populated(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
    fake_counts: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = [
        ContactRow(id=42, name="Маша", pipeline_added_at=datetime(2026, 4, 21)),
    ]
    fake_counts.compute_counts.return_value = _zero_counts()
    fake_reader.count_active.return_value = 1
    fake_events.get_batch_for_contacts.return_value = {42: []}

    svc = ListPageService(
        reader=fake_reader,
        events=fake_events,
        counts_reader=fake_counts,
    )
    page = await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    assert len(page.rows) == 1
    row = page.rows[0]
    assert row.id == 42
    assert row.name == "Маша"
    assert row.track_a.period_kind == PeriodKind.EMPTY
    assert row.card_mode == CardMode.NORMAL


async def test_taskgroup_skips_events_fetch_when_empty(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
    fake_counts: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_counts.compute_counts.return_value = _zero_counts()
    fake_reader.count_active.return_value = 0
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(
        reader=fake_reader,
        events=fake_events,
        counts_reader=fake_counts,
    )
    await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    fake_reader.get_page.assert_awaited_once()
    fake_counts.compute_counts.assert_awaited_once()
    fake_reader.count_active.assert_awaited_once()
    fake_events.get_batch_for_contacts.assert_not_awaited()


async def test_events_batch_fetched_when_rows_present(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
    fake_counts: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = [
        ContactRow(id=1, name="A", pipeline_added_at=datetime(2026, 4, 1)),
        ContactRow(id=2, name="B", pipeline_added_at=datetime(2026, 4, 2)),
    ]
    fake_counts.compute_counts.return_value = _zero_counts()
    fake_reader.count_active.return_value = 2
    fake_events.get_batch_for_contacts.return_value = {1: [], 2: []}

    svc = ListPageService(
        reader=fake_reader,
        events=fake_events,
        counts_reader=fake_counts,
    )
    await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    fake_events.get_batch_for_contacts.assert_awaited_once_with([1, 2])


async def test_total_unfiltered_populated_when_filter_active(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
    fake_counts: AsyncMock,
) -> None:
    """PM-S7-11: total_unfiltered must reflect count_active when filter set."""
    fake_reader.get_page.return_value = [
        ContactRow(id=i, name=f"C{i}", pipeline_added_at=datetime(2026, 4, 1))
        for i in range(1, 8)
    ]
    fake_counts.compute_counts.return_value = _zero_counts()
    fake_reader.count_active.return_value = 47  # full active set
    fake_events.get_batch_for_contacts.return_value = {
        i: [_pipeline_event(i)] for i in range(1, 8)
    }

    svc = ListPageService(
        reader=fake_reader,
        events=fake_events,
        counts_reader=fake_counts,
    )
    # All rows have added_to_pipeline event → is_fresh_cycle=True → NEW.
    page = await svc.fetch_page(
        telegram_id=1,
        filter_=FilterCategory.NEW,
        page=1,
    )

    assert page.filter == FilterCategory.NEW
    assert page.total_unfiltered == 47
    assert page.total == 7
    assert len(page.rows) == 5


async def test_filter_excludes_non_matching_rows(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
    fake_counts: AsyncMock,
) -> None:
    """PERIOD filter: a NEW row (all-empty tracks) must NOT match."""
    fake_reader.get_page.return_value = [
        ContactRow(id=1, name="A", pipeline_added_at=datetime(2026, 4, 1)),
    ]
    fake_counts.compute_counts.return_value = _zero_counts()
    fake_reader.count_active.return_value = 1
    fake_events.get_batch_for_contacts.return_value = {1: []}

    svc = ListPageService(
        reader=fake_reader,
        events=fake_events,
        counts_reader=fake_counts,
    )
    page = await svc.fetch_page(
        telegram_id=1,
        filter_=FilterCategory.TRACK_A,
        page=1,
    )

    assert page.rows == ()
    assert page.total == 0
    assert page.total_unfiltered == 1


async def test_page_clamped_when_filter_shrinks_set(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
    fake_counts: AsyncMock,
) -> None:
    """PM-S7-3: page=99 with 1 matching row -> clamped to page=1."""
    fake_reader.get_page.return_value = [
        ContactRow(id=1, name="A", pipeline_added_at=datetime(2026, 4, 1)),
    ]
    fake_counts.compute_counts.return_value = _zero_counts()
    fake_reader.count_active.return_value = 1
    fake_events.get_batch_for_contacts.return_value = {1: [_pipeline_event(1)]}

    svc = ListPageService(
        reader=fake_reader,
        events=fake_events,
        counts_reader=fake_counts,
    )
    page = await svc.fetch_page(
        telegram_id=1,
        filter_=FilterCategory.NEW,
        page=99,
    )

    assert page.page == 1  # clamped
    assert len(page.rows) == 1
