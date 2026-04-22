"""ListPageService contract tests -- mocks the reader + events repo."""

from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from potential.models.enums import CardMode, FilterCategory, TrackStateKind
from potential.models.list_page import ContactRow
from potential.services.list_service import ListPageService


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
    fake_reader.get_filter_counts.return_value = dict.fromkeys(FilterCategory, 0)
    fake_reader.count_active.return_value = 0
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    assert page.rows == ()
    assert page.page == 1
    assert page.total_pages == 0
    assert page.total == 0


async def test_rows_fully_populated(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = [
        ContactRow(id=42, name="Маша", pipeline_added_at=datetime(2026, 4, 21)),
    ]
    fake_reader.get_filter_counts.return_value = dict.fromkeys(FilterCategory, 0)
    fake_reader.count_active.return_value = 1
    fake_events.get_batch_for_contacts.return_value = {42: []}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    assert len(page.rows) == 1
    row = page.rows[0]
    assert row.id == 42
    assert row.name == "Маша"
    assert row.track_a.kind == TrackStateKind.EMPTY  # S2 stub
    assert row.card_mode == CardMode.NORMAL


async def test_taskgroup_skips_events_fetch_when_empty(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_reader.get_filter_counts.return_value = dict.fromkeys(FilterCategory, 0)
    fake_reader.count_active.return_value = 0
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    fake_reader.get_page.assert_awaited_once()
    fake_reader.get_filter_counts.assert_awaited_once()
    fake_reader.count_active.assert_awaited_once()
    # Batch events fetch only needed when rows are non-empty.
    fake_events.get_batch_for_contacts.assert_not_awaited()


async def test_events_batch_fetched_when_rows_present(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = [
        ContactRow(id=1, name="A", pipeline_added_at=datetime(2026, 4, 1)),
        ContactRow(id=2, name="B", pipeline_added_at=datetime(2026, 4, 2)),
    ]
    fake_reader.get_filter_counts.return_value = dict.fromkeys(FilterCategory, 0)
    fake_reader.count_active.return_value = 2
    fake_events.get_batch_for_contacts.return_value = {1: [], 2: []}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    fake_events.get_batch_for_contacts.assert_awaited_once_with([1, 2])


async def test_total_pages_computed_correctly(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_reader.get_filter_counts.return_value = dict.fromkeys(FilterCategory, 0)
    fake_reader.count_active.return_value = 25  # 3 pages of 10
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    assert page.total == 25
    assert page.total_pages == 3


async def test_offset_computed_from_page(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_reader.get_filter_counts.return_value = dict.fromkeys(FilterCategory, 0)
    fake_reader.count_active.return_value = 0
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    await svc.fetch_page(telegram_id=1, filter_=None, page=3)

    # page=3 -> offset=20 (2 pages of 10 preceding)
    kwargs = fake_reader.get_page.call_args.kwargs
    assert kwargs["offset"] == 20
    assert kwargs["limit"] == 10
