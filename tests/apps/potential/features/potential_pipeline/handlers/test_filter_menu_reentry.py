"""S58 Bugfix 2: filter re-entry must pass sub_counts for Level 2 rendering."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fakeredis.aioredis import FakeRedis

from apps.potential.features.potential_pipeline.callbacks import PotFilterPick
from apps.potential.features.potential_pipeline.handlers.filter_menu import (
    handle_pot_filter_pick,
)
from apps.potential.models.enums import FilterCategory, SubFilterKind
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
    return cb


def _callback_answer() -> MagicMock:
    return MagicMock(text=None)


def _list_fetcher(
    *,
    rows: tuple[Any, ...] = (MagicMock(unseen_lab_msgs=0, unseen_doctor_msgs=0),),
    sub_counts: dict[SubFilterKind, int] | None = None,
) -> AsyncMock:
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = ListPageData(
        rows=rows,
        page=1,
        total_pages=1,
        total=1,
        filter=FilterCategory.TRACK_B,
        counts=dict.fromkeys(FilterCategory, 1),
        sub_counts=sub_counts,
    )
    return fetcher


def _counts_reader(counts: dict[FilterCategory, int] | None = None) -> AsyncMock:
    reader = AsyncMock()
    reader.compute_counts.return_value = counts or dict.fromkeys(FilterCategory, 5)
    return reader


async def test_reentry_with_sub_filter_category_passes_sub_counts(
    redis: FakeRedis,
    session: RedisPotentialSession,
) -> None:
    """Re-entering TRACK_B (has sub-filters) must call fire_and_forget_filter_with_list
    with sub_counts so Level 2 keyboard renders."""
    tid = 42
    await _set_msg_id(redis, tid, 999)
    await session.save_ui_state(
        tid,
        page=1,
        filter_key=FilterCategory.TRACK_B.value,
        opened_contact_id=None,
    )
    sub_counts = {SubFilterKind.ANALYSES: 3, SubFilterKind.DOCTOR: 2}
    fetcher = _list_fetcher(sub_counts=sub_counts)

    with (
        patch(
            "apps.potential.features.potential_pipeline.handlers.filter_menu.fire_and_forget_filter_with_list",
        ) as mock_ffwl,
        patch(
            "apps.potential.features.potential_pipeline.handlers.filter_menu.fire_and_forget_filter_keyboard",
        ),
    ):
        await handle_pot_filter_pick(
            _cb(tid),
            PotFilterPick(category=FilterCategory.TRACK_B),
            _callback_answer(),
            session=session,
            counts_reader=_counts_reader(),
            list_fetcher=fetcher,
        )
        mock_ffwl.assert_called_once()
        call_kwargs = mock_ffwl.call_args.kwargs
        assert call_kwargs.get("sub_counts") == sub_counts


async def test_reentry_without_sub_filters_passes_none_sub_counts(
    redis: FakeRedis,
    session: RedisPotentialSession,
) -> None:
    """Re-entering NEW (no sub-filters) passes sub_counts=None."""
    tid = 42
    await _set_msg_id(redis, tid, 999)
    await session.save_ui_state(
        tid,
        page=1,
        filter_key=FilterCategory.NEW.value,
        opened_contact_id=None,
    )
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = ListPageData(
        rows=(MagicMock(unseen_lab_msgs=0, unseen_doctor_msgs=0),),
        page=1,
        total_pages=1,
        total=1,
        filter=FilterCategory.NEW,
        counts=dict.fromkeys(FilterCategory, 1),
        sub_counts=None,
    )

    with (
        patch(
            "apps.potential.features.potential_pipeline.handlers.filter_menu.fire_and_forget_filter_with_list",
        ) as mock_ffwl,
        patch(
            "apps.potential.features.potential_pipeline.handlers.filter_menu.fire_and_forget_filter_keyboard",
        ),
    ):
        await handle_pot_filter_pick(
            _cb(tid),
            PotFilterPick(category=FilterCategory.NEW),
            _callback_answer(),
            session=session,
            counts_reader=_counts_reader(),
            list_fetcher=fetcher,
        )
        mock_ffwl.assert_called_once()
        call_kwargs = mock_ffwl.call_args.kwargs
        assert call_kwargs.get("sub_counts") is None
