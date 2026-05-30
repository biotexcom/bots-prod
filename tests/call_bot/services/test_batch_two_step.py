"""Two-step build: ad leads on top, cursor from the normal portion only."""

from datetime import UTC, datetime

import pytest

from call_bot.models.batch_result import BatchResult
from call_bot.models.contact import Contact
from call_bot.services.batch_service import BatchService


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

    async def assign_priority_batch(self, tg: int, count: int) -> list[Contact]:
        return self._priority

    async def assign_batch(
        self, tg: int, count: int, after_id: int = 0
    ) -> list[Contact]:
        return self._normal


@pytest.fixture
def service_factory():  # type: ignore[no-untyped-def]
    def make(priority: list[Contact], normal: list[Contact]) -> BatchService:
        svc = BatchService.__new__(BatchService)
        svc._reader = _Reader(priority, normal)  # type: ignore[attr-defined]
        return svc

    return make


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
