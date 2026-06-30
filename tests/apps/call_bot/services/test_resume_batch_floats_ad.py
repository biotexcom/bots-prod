"""resume_batch floats fresh ad leads to the top; cursor from normal only."""

from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from apps.call_bot.common.constants import BATCH_SIZE
from apps.call_bot.models.contact import Contact
from apps.call_bot.services.batch_service import BatchService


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

    async def get_assigned_ids(self, telegram_id: int) -> list[int]:
        raise NotImplementedError  # resume_batch never asks for bare ids

    async def get_assigned_contacts(self, telegram_id: int) -> list[Contact]:
        return self._a


class _Reader:
    async def assign_priority_batch(
        self, telegram_id: int, count: int, sources: frozenset[str]
    ) -> list[Contact]:
        return []

    async def assign_batch(
        self, telegram_id: int, count: int, after_id: int = 0
    ) -> list[Contact]:
        return []

    async def count_all(self) -> int:
        raise NotImplementedError  # resume_batch never counts

    async def get_id_at_offset(self, offset: int) -> int:
        raise NotImplementedError  # resume_batch never repositions


@pytest.fixture
def svc_factory():  # type: ignore[no-untyped-def]
    def make(assigned: list[Contact]) -> BatchService:
        svc = BatchService.__new__(BatchService)
        svc._assignment_fetcher = _Fetcher(assigned)
        svc._reader = _Reader()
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


async def test_resume_renders_at_most_batch_size(svc_factory) -> None:  # type: ignore[no-untyped-def]
    # 12 assigned (2 fresh ad + 10 normal) → exactly 10 rendered, ads first,
    # overflow stays assigned but unrendered (AD4 decision 4).
    existing = [_c(101, ad=True), _c(102, ad=True)] + [_c(i) for i in range(1, 11)]
    svc = svc_factory(existing)
    result = await svc.resume_batch(1)
    assert result is not None
    assert len(result.contacts) == BATCH_SIZE
    assert [c.id for c in result.contacts[:2]] == [101, 102]
    assert [c.id for c in result.contacts[2:]] == list(range(1, 9))


async def test_resume_trim_cursor_is_max_rendered_normal_id(svc_factory) -> None:  # type: ignore[no-untyped-def]
    # cursor = max id of the RENDERED normal portion (not the trimmed overflow).
    existing = [_c(101, ad=True), _c(102, ad=True)] + [_c(i) for i in range(1, 11)]
    svc = svc_factory(existing)
    result = await svc.resume_batch(1)
    assert result is not None
    assert result.cursor == 8  # normals 9 and 10 were trimmed off


async def test_resume_all_fresh_ad_cursor_zero(svc_factory) -> None:  # type: ignore[no-untyped-def]
    # >10 fresh ads → no normal rendered → cursor 0 (wrap-around start;
    # design §6 "resume_batch with >10 assigned").
    existing = [_c(100 + i, ad=True) for i in range(12)]
    svc = svc_factory(existing)
    result = await svc.resume_batch(1)
    assert result is not None
    assert len(result.contacts) == BATCH_SIZE
    assert result.cursor == 0


@given(
    raw=st.lists(
        st.tuples(st.integers(min_value=1, max_value=10_000), st.booleans()),
        min_size=1,
        max_size=15,
        unique_by=lambda t: t[0],
    )
)
async def test_resume_render_invariants(raw: list[tuple[int, bool]]) -> None:
    # Property over ANY assigned mix (AD4): rendered = (ads + normals, input
    # order kept)[:BATCH_SIZE]; cursor = max RENDERED normal id, 0 if none.
    existing = [_c(cid, ad=ad) for cid, ad in raw]
    svc = BatchService.__new__(BatchService)
    svc._assignment_fetcher = _Fetcher(existing)
    svc._reader = _Reader()
    result = await svc.resume_batch(1)
    assert result is not None
    ads = [c for c in existing if c.source == "telegram_ad"]
    normals = [c for c in existing if c.source is None]
    assert result.contacts == (ads + normals)[:BATCH_SIZE]
    rendered_normal_ids = [c.id for c in result.contacts if c.source is None]
    assert result.cursor == max(rendered_normal_ids, default=0)
