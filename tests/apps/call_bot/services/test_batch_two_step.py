"""Two-step build: ad leads on top, cursor from the normal portion only."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from apps.call_bot.common.constants import BATCH_SIZE
from apps.call_bot.models.batch_result import BatchResult
from apps.call_bot.models.contact import Contact
from apps.call_bot.services.batch_service import BatchService


def _contact(cid: int, *, ad: bool = False) -> Contact:
    now = datetime(2026, 5, 30, tzinfo=UTC)
    return Contact.model_validate(
        {
            "id": cid,
            "created_at": now,
            "updated_at": now,
            "source": "telegram_ad" if ad else None,
        }
    )


class _Reader:
    def __init__(self, priority: list[Contact], normal: list[Contact]) -> None:
        self._priority = priority
        self._normal = normal

    async def assign_priority_batch(
        self, telegram_id: int, count: int, sources: frozenset[str]
    ) -> list[Contact]:
        return self._priority

    async def assign_batch(
        self, telegram_id: int, count: int, after_id: int = 0
    ) -> list[Contact]:
        return self._normal

    async def count_all(self) -> int:
        raise NotImplementedError  # two-step build never counts

    async def get_id_at_offset(self, offset: int) -> int:
        raise NotImplementedError  # two-step build never repositions


class _PoolReader:
    def __init__(self, sources: frozenset[str]) -> None:
        self._sources = sources

    async def get_ad_pool_sources(self, telegram_id: int) -> frozenset[str]:
        return self._sources


@pytest.fixture
def service_factory():  # type: ignore[no-untyped-def]
    def make(priority: list[Contact], normal: list[Contact]) -> BatchService:
        svc = BatchService.__new__(BatchService)
        svc._reader = _Reader(priority, normal)
        svc._ad_pool_reader = _PoolReader(frozenset({"telegram_ad"}))
        return svc

    return make


async def test_non_pool_manager_skips_priority_step() -> None:
    # AD4 gate (a): no ad-pool flag → the priority step is never consulted.
    reader = AsyncMock()
    reader.assign_batch.return_value = []
    ad_pool_reader = AsyncMock()
    ad_pool_reader.get_ad_pool_sources.return_value = frozenset()
    svc = BatchService(
        reader=reader,
        assignment_releaser=AsyncMock(),
        assignment_fetcher=AsyncMock(),
        call_state=AsyncMock(),
        manager_reader=AsyncMock(),
        ad_pool_reader=ad_pool_reader,
    )
    await svc.build_priority_batch(1, 0)
    reader.assign_priority_batch.assert_not_awaited()


async def test_pool_manager_priority_limited_to_her_sources() -> None:
    reader = AsyncMock()
    reader.assign_priority_batch.return_value = []
    reader.assign_batch.return_value = []
    ad_pool_reader = AsyncMock()
    ad_pool_reader.get_ad_pool_sources.return_value = frozenset({"telegram_ad"})
    svc = BatchService(
        reader=reader,
        assignment_releaser=AsyncMock(),
        assignment_fetcher=AsyncMock(),
        call_state=AsyncMock(),
        manager_reader=AsyncMock(),
        ad_pool_reader=ad_pool_reader,
    )
    await svc.build_priority_batch(1, 0)
    reader.assign_priority_batch.assert_awaited_once_with(
        1, BATCH_SIZE, frozenset({"telegram_ad"})
    )


async def test_ad_leads_prepended_cursor_from_normal(service_factory) -> None:  # type: ignore[no-untyped-def]
    priority = [_contact(999, ad=True)]
    normal = [_contact(10), _contact(11), _contact(12)]
    svc = service_factory(priority, normal)

    result: BatchResult = await svc.build_priority_batch(tg=1, after_id=5)

    assert [c.id for c in result.contacts] == [999, 10, 11, 12]
    assert result.cursor == 12  # normal max, NOT 999


async def test_no_ad_leads_plain_batch(service_factory) -> None:  # type: ignore[no-untyped-def]
    svc = service_factory([], [_contact(10), _contact(11)])
    result = await svc.build_priority_batch(tg=1, after_id=5)
    assert [c.id for c in result.contacts] == [10, 11]
    assert result.cursor == 11


async def test_ad_only_batch_keeps_prior_cursor(service_factory) -> None:  # type: ignore[no-untyped-def]
    svc = service_factory([_contact(999, ad=True)], [])
    result = await svc.build_priority_batch(tg=1, after_id=5)
    assert [c.id for c in result.contacts] == [999]
    assert result.cursor == 5  # prior cursor preserved
