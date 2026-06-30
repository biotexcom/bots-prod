"""ListPageService cache integration: populate on miss, serve on hit, bust."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from apps.potential.features.potential_pipeline.handlers.navigate_to_list import (
    fetch_list_preserving_ui,
)
from apps.potential.models.list_page import ContactRow
from apps.potential.services.list_cache import ListRowCache
from apps.potential.services.list_service import ListPageService


def _contact_row(i: int) -> ContactRow:
    return ContactRow(id=i, name=f"C{i}", pipeline_added_at=datetime(2026, 4, 1))


@pytest.fixture
def reader_mock() -> AsyncMock:
    m = AsyncMock()
    m.get_page.return_value = [_contact_row(1), _contact_row(2), _contact_row(3)]
    return m


@pytest.fixture
def events_mock() -> AsyncMock:
    m = AsyncMock()
    m.get_batch_for_contacts.return_value = {}
    return m


@pytest.fixture
def cache() -> ListRowCache:
    return ListRowCache(maxsize=100, ttl=15)


@pytest.fixture
def list_service(
    reader_mock: AsyncMock, events_mock: AsyncMock, cache: ListRowCache
) -> ListPageService:
    return ListPageService(reader=reader_mock, events=events_mock, cache=cache)


async def test_first_fetch_populates_cache(
    list_service: ListPageService, reader_mock: AsyncMock, cache: ListRowCache
) -> None:
    assert cache.get(1) is None
    await list_service.fetch_page(1, filter_=None, page=1)
    assert cache.get(1) is not None
    reader_mock.get_page.assert_awaited_once()


async def test_second_fetch_served_from_cache(
    list_service: ListPageService, reader_mock: AsyncMock
) -> None:
    await list_service.fetch_page(1, filter_=None, page=1)
    # A different page reads the SAME folded set from cache — no second DB pull.
    await list_service.fetch_page(1, filter_=None, page=2)
    reader_mock.get_page.assert_awaited_once()


async def test_invalidate_forces_refetch(
    list_service: ListPageService, reader_mock: AsyncMock
) -> None:
    await list_service.fetch_page(1, filter_=None, page=1)
    await list_service.invalidate(1)
    await list_service.fetch_page(1, filter_=None, page=1)
    assert reader_mock.get_page.await_count == 2


async def test_fetch_list_preserving_ui_busts_cache(
    list_service: ListPageService, cache: ListRowCache
) -> None:
    # Seed a stale sentinel; fetch_list_preserving_ui must invalidate then refold.
    cache.set(1, [])
    session = AsyncMock()
    session.save_ui_state.return_value = None
    ui = {
        "page": 1,
        "filter": None,
        "opened_contact_id": None,
        "search_query": None,
        "sub_filter": None,
    }
    await fetch_list_preserving_ui(session, list_service, 1, ui)  # type: ignore[arg-type]
    cached = cache.get(1)
    assert cached is not None
    assert len(cached) == 3  # refolded from the reader, not the empty sentinel
