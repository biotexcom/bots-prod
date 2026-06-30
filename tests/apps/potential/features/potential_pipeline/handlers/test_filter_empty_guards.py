"""S48 Fix 3: empty filter result → popup instead of blank list."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from fakeredis.aioredis import FakeRedis

from apps.potential.features.potential_pipeline.callbacks import (
    PotFilterPage,
    PotFilterPick,
)
from apps.potential.features.potential_pipeline.handlers.filter_menu import (
    handle_pot_filter_page,
    handle_pot_filter_pick,
)
from apps.potential.models.enums import FilterCategory
from apps.potential.models.list_page import ListPageData
from apps.potential.repositories.redis_potential_session import RedisPotentialSession


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def session(redis: FakeRedis) -> RedisPotentialSession:
    return RedisPotentialSession(redis)


async def _set_msg_id(redis: FakeRedis, tid: int, msg_id: int) -> None:
    await redis.hset(f"call:session:{tid}", "main_msg_id", str(msg_id))  # type: ignore[misc]


def _cb(tid: int = 42) -> MagicMock:
    user = MagicMock(id=tid)
    cb = MagicMock(from_user=user)
    cb.bot = MagicMock()
    cb.bot.edit_message_text = AsyncMock()
    cb.bot.edit_message_reply_markup = AsyncMock()
    return cb


def _empty_page(filter_: FilterCategory | None = None) -> ListPageData:
    return ListPageData(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=filter_,
        counts=dict.fromkeys(FilterCategory, 0),
    )


async def test_filter_page_empty_result_shows_popup(
    session: RedisPotentialSession,
    redis: FakeRedis,
) -> None:
    await _set_msg_id(redis, 42, 999)
    await session.save_ui_state(
        42,
        page=1,
        filter_key="track_b",
        opened_contact_id=None,
    )
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = _empty_page(FilterCategory.TRACK_B)
    ca = AsyncMock()
    ca.text = None

    await handle_pot_filter_page(
        _cb(),
        PotFilterPage(page=2),
        ca,
        session=session,
        list_fetcher=fetcher,
    )

    assert ca.text is not None
    assert "Нет кандидаток" in ca.text or "nomzod yo'q" in ca.text


async def test_filter_pick_reentry_empty_result_shows_popup(
    session: RedisPotentialSession,
    redis: FakeRedis,
) -> None:
    await _set_msg_id(redis, 42, 999)
    await session.save_ui_state(
        42,
        page=1,
        filter_key="track_a",
        opened_contact_id=None,
    )
    counts = AsyncMock()
    counts.compute_counts.return_value = {
        **dict.fromkeys(FilterCategory, 0),
        FilterCategory.TRACK_A: 3,
    }
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = _empty_page(FilterCategory.TRACK_A)
    ca = AsyncMock()
    ca.text = None

    await handle_pot_filter_pick(
        _cb(),
        PotFilterPick(category=FilterCategory.TRACK_A),
        ca,
        session=session,
        counts_reader=counts,
        list_fetcher=fetcher,
    )

    assert ca.text is not None
    assert "Нет кандидаток" in ca.text or "nomzod yo'q" in ca.text
