"""S48 Fix 5: fetch_page skips internal compute_counts when counts provided."""

from unittest.mock import AsyncMock

import pytest

from potential.models.enums import FilterCategory
from potential.services.list_service import ListPageService


def _zero_counts() -> dict[FilterCategory, int]:
    return dict.fromkeys(FilterCategory, 0)


@pytest.fixture
def fake_reader() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_events() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_counts() -> AsyncMock:
    return AsyncMock()


async def test_precomputed_counts_skips_internal_compute(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
    fake_counts: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_reader.count_active.return_value = 0
    fake_events.get_batch_for_contacts.return_value = {}
    pre = _zero_counts()

    svc = ListPageService(
        reader=fake_reader, events=fake_events, counts_reader=fake_counts
    )
    result = await svc.fetch_page(42, filter_=None, page=1, counts=pre)

    fake_counts.compute_counts.assert_not_awaited()
    assert result.counts is pre


async def test_no_counts_param_computes_internally(
    fake_reader: AsyncMock,
    fake_events: AsyncMock,
    fake_counts: AsyncMock,
) -> None:
    fake_reader.get_page.return_value = []
    fake_reader.count_active.return_value = 0
    fake_counts.compute_counts.return_value = _zero_counts()
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(
        reader=fake_reader, events=fake_events, counts_reader=fake_counts
    )
    result = await svc.fetch_page(42, filter_=None, page=1)

    fake_counts.compute_counts.assert_awaited_once_with(42)
    assert result.counts == _zero_counts()
