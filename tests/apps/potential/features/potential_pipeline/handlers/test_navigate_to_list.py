"""S58 Bugfixes 3+4+5: fetch_list_preserving_ui unit tests."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import pytest
from fakeredis.aioredis import FakeRedis

from apps.potential.features.potential_pipeline.handlers.navigate_to_list import (
    fetch_list_preserving_ui,
)
from apps.potential.models.enums import FilterCategory, SubFilterKind
from apps.potential.models.list_page import ListPageData
from apps.potential.repositories.redis_potential_session import (
    SCREEN_LIST,
    PotentialUIState,
    RedisPotentialSession,
)


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def session(redis: FakeRedis) -> RedisPotentialSession:
    return RedisPotentialSession(redis)


def _make_page_data(
    *,
    rows: tuple[Any, ...] = (),
    page: int = 1,
    total: int = 0,
    filter_: FilterCategory | None = None,
) -> ListPageData:
    return ListPageData(
        rows=rows if rows else (),
        page=page,
        total_pages=max(1, page),
        total=total,
        filter=filter_,
        counts=dict.fromkeys(FilterCategory, 0),
    )


def _ui(
    *,
    page: int = 1,
    filter_key: str | None = None,
    search_query: str | None = None,
    sub_filter: str | None = None,
) -> PotentialUIState:
    return PotentialUIState(
        page=page,
        filter=filter_key,
        opened_contact_id=None,
        search_query=search_query,
        sub_filter=sub_filter,
        current_screen=None,
    )


async def test_preserves_filter_and_page(
    session: RedisPotentialSession,
) -> None:
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = _make_page_data(
        rows=(object(),),
        page=3,
        total=5,
        filter_=FilterCategory.TRACK_B,
    )
    ui = _ui(page=3, filter_key=FilterCategory.TRACK_B.value)

    result = await fetch_list_preserving_ui(session, fetcher, 42, ui)

    assert result.page == 3
    fetcher.fetch_page.assert_called_once()
    call_kwargs = fetcher.fetch_page.call_args.kwargs
    assert call_kwargs.get("filter_") == FilterCategory.TRACK_B


async def test_preserves_search_query(
    session: RedisPotentialSession,
) -> None:
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = _make_page_data(rows=(object(),), total=1)
    ui = _ui(search_query="Мадина")

    result = await fetch_list_preserving_ui(session, fetcher, 42, ui)

    assert result is not None
    call_kwargs = fetcher.fetch_page.call_args.kwargs
    assert call_kwargs.get("search_query") == "Мадина"


async def test_preserves_sub_filter(
    session: RedisPotentialSession,
) -> None:
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = _make_page_data(
        rows=(object(),),
        total=1,
        filter_=FilterCategory.TRACK_B,
    )
    ui = _ui(
        filter_key=FilterCategory.TRACK_B.value,
        sub_filter=SubFilterKind.ANALYSES.value,
    )

    result = await fetch_list_preserving_ui(session, fetcher, 42, ui)

    assert result is not None
    call_kwargs = fetcher.fetch_page.call_args.kwargs
    assert call_kwargs.get("sub_filter") == SubFilterKind.ANALYSES


async def test_filter_with_search_uses_filter_not_search(
    session: RedisPotentialSession,
) -> None:
    """Filter + search mutual exclusion: filter wins, search_query=None."""
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = _make_page_data(
        rows=(object(),),
        total=1,
        filter_=FilterCategory.TRACK_A,
    )
    ui = _ui(
        filter_key=FilterCategory.TRACK_A.value,
        search_query="should be ignored",
    )

    await fetch_list_preserving_ui(session, fetcher, 42, ui)

    call_kwargs = fetcher.fetch_page.call_args.kwargs
    assert call_kwargs.get("search_query") is None


async def test_fallback_on_empty_with_filter(
    session: RedisPotentialSession,
) -> None:
    """Empty results with filter → fallback to page 1 unfiltered."""
    fetcher = AsyncMock()
    fetcher.fetch_page.side_effect = [
        _make_page_data(rows=(), total=0, filter_=FilterCategory.TRACK_B),
        _make_page_data(rows=(object(),), total=1),
    ]
    ui = _ui(
        page=5,
        filter_key=FilterCategory.TRACK_B.value,
        sub_filter=SubFilterKind.ANALYSES.value,
    )

    await fetch_list_preserving_ui(session, fetcher, 42, ui)

    assert fetcher.fetch_page.call_count == 2
    second_call = fetcher.fetch_page.call_args_list[1]
    assert second_call.kwargs.get("filter_") is None
    assert second_call.kwargs.get("page") == 1

    saved = await session.get_ui_state(42)
    assert saved["filter"] is None
    assert saved["sub_filter"] is None
    assert saved["search_query"] is None


async def test_no_fallback_on_empty_without_filter(
    session: RedisPotentialSession,
) -> None:
    """Empty results WITHOUT filter → no fallback, return as-is."""
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = _make_page_data(rows=(), total=0)
    ui = _ui(page=1)

    result = await fetch_list_preserving_ui(session, fetcher, 42, ui)

    assert fetcher.fetch_page.call_count == 1
    assert result.total == 0


async def test_saves_ui_state_with_cleared_contact(
    redis: FakeRedis,
    session: RedisPotentialSession,
) -> None:
    """After fetching, saves UI state with opened_contact_id=None."""
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = _make_page_data(
        rows=(object(),),
        page=2,
        total=3,
        filter_=FilterCategory.IDLE,
    )
    ui = _ui(page=2, filter_key=FilterCategory.IDLE.value)

    await fetch_list_preserving_ui(session, fetcher, 42, ui)

    saved = await session.get_ui_state(42)
    assert saved["opened_contact_id"] is None
    assert saved["page"] == 2
    assert saved["filter"] == FilterCategory.IDLE.value


async def test_fallback_on_empty_with_search_query(
    session: RedisPotentialSession,
) -> None:
    """Empty results with search_query only → fallback to page 1 unfiltered."""
    fetcher = AsyncMock()
    fetcher.fetch_page.side_effect = [
        _make_page_data(rows=(), total=0),
        _make_page_data(rows=(object(),), total=1),
    ]
    ui = _ui(search_query="Мадина")

    await fetch_list_preserving_ui(session, fetcher, 42, ui)

    assert fetcher.fetch_page.call_count == 2
    second_call = fetcher.fetch_page.call_args_list[1]
    assert second_call.kwargs.get("filter_") is None
    assert second_call.kwargs.get("page") == 1


async def test_none_page_defaults_to_1(
    session: RedisPotentialSession,
) -> None:
    """page=0 (Redis default for missing) → treated as 1."""
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = _make_page_data(rows=(object(),), page=1, total=1)
    ui = _ui(page=0)

    await fetch_list_preserving_ui(session, fetcher, 42, ui)

    call_kwargs = fetcher.fetch_page.call_args.kwargs
    assert call_kwargs.get("page") == 1


async def test_stamps_the_list_screen_for_the_verdict_mirror(
    session: RedisPotentialSession,
) -> None:
    """Owner 2026-08-18: every path through this helper ends with the LIST on
    screen (tab switch, back-from-card, transfer, archive/return tails), so it
    stamps SCREEN_LIST — the doctor-verdict mirror repaints only screens it can
    see. Proven missing live: `mirror_push_skipped reason=card_not_open` after
    a tab switch."""
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = _make_page_data(rows=(object(),), total=1)

    await fetch_list_preserving_ui(session, fetcher, 42, _ui())

    ui_after = await session.get_ui_state(42)
    assert ui_after["current_screen"] == SCREEN_LIST
