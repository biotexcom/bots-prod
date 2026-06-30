"""S48 Fix 5 / S63: fetch_page passes preloaded counts through, else inline."""

from unittest.mock import AsyncMock

import pytest

from apps.potential.models.enums import FilterCategory
from apps.potential.services.list_service import ListPageService


def _zero_counts() -> dict[FilterCategory, int]:
    return dict.fromkeys(FilterCategory, 0)


@pytest.fixture
def fake_reader() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_events() -> AsyncMock:
    return AsyncMock()


async def test_precomputed_counts_skips_internal_compute(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_events.get_batch_for_contacts.return_value = {}
    pre = _zero_counts()

    svc = ListPageService(reader=fake_reader, events=fake_events)
    result = await svc.fetch_page(42, filter_=None, page=1, counts=pre)

    fake_reader.count_active.assert_not_awaited()
    assert result.counts is pre


async def test_no_counts_param_computes_internally(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    result = await svc.fetch_page(42, filter_=None, page=1)

    # No rows → inline counts are all-zero across every category.
    fake_reader.count_active.assert_not_awaited()
    assert result.counts == _zero_counts()
