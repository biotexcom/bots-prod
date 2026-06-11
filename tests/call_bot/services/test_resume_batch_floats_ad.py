"""resume_batch floats fresh ad leads to the top; cursor from normal only."""

from datetime import UTC, datetime

import pytest

from call_bot.models.contact import Contact
from call_bot.services.batch_service import BatchService


def _c(cid: int, *, ad: bool = False) -> Contact:
    now = datetime(2026, 5, 30, tzinfo=UTC)
    return Contact.model_validate(
        {
            "id": cid,
            "created_at": now,
            "updated_at": now,
            "source": "telegram_ad" if ad else None,
        }
    )


class _Fetcher:
    def __init__(self, assigned: list[Contact]) -> None:
        self._a = assigned

    async def get_assigned_contacts(self, tg: int) -> list[Contact]:
        return self._a


class _Reader:
    async def assign_priority_batch(
        self, tg: int, count: int, sources: frozenset[str]
    ) -> list[Contact]:
        return []

    async def assign_batch(
        self, tg: int, count: int, after_id: int = 0
    ) -> list[Contact]:
        return []


@pytest.fixture
def svc_factory():  # type: ignore[no-untyped-def]
    def make(assigned: list[Contact]) -> BatchService:
        svc = BatchService.__new__(BatchService)
        svc._assignment_fetcher = _Fetcher(assigned)  # type: ignore[attr-defined]
        svc._reader = _Reader()  # type: ignore[attr-defined]
        return svc

    return make


async def test_fresh_ad_floats_to_top(svc_factory) -> None:  # type: ignore[no-untyped-def]
    svc = svc_factory([_c(10), _c(11), _c(999, ad=True)])
    result = await svc.resume_batch(1)
    assert result is not None
    assert [c.id for c in result.contacts] == [999, 10, 11]
    assert result.cursor == 11  # normal max, not the floated ad lead


async def test_none_when_no_assigned(svc_factory) -> None:  # type: ignore[no-untyped-def]
    svc = svc_factory([])
    assert await svc.resume_batch(1) is None
