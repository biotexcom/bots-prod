"""S18b: filter-menu handler tests — open / pick / reset / back-to-list.

Module-level handle_* helpers tested directly with AsyncMock deps.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from fakeredis.aioredis import FakeRedis

from potential.features.potential_pipeline.callbacks import (
    PotFilterMeta,
    PotFilterPick,
)
from potential.features.potential_pipeline.handlers.filter_menu import (
    create_filter_menu_router,
    handle_open_filter_menu,
    handle_pot_filter_back_to_list,
    handle_pot_filter_pick,
    handle_pot_filter_reset,
)
from potential.models.enums import FilterCategory, PotFilterAction
from potential.models.list_page import ListPageData
from potential.repositories.redis_potential_session import RedisPotentialSession


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def session(redis: FakeRedis) -> RedisPotentialSession:
    return RedisPotentialSession(redis)


async def _set_msg_id(redis: FakeRedis, tid: int, msg_id: int) -> None:
    await redis.hset(f"call:session:{tid}", "main_msg_id", str(msg_id))  # type: ignore[misc]


def _cb(*, action_data: str = "flm:open") -> MagicMock:
    user = MagicMock(id=42)
    cb = MagicMock(from_user=user, data=action_data)
    cb.bot = MagicMock()
    cb.bot.edit_message_text = AsyncMock()
    cb.bot.edit_message_reply_markup = AsyncMock()
    return cb


def _state() -> AsyncMock:
    s = AsyncMock()
    s.set_state = AsyncMock()
    return s


def _list_fetcher() -> AsyncMock:
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = ListPageData(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=None,
        counts=dict.fromkeys(FilterCategory, 0),
    )
    return fetcher


# ---- open menu ------------------------------------------------------------


async def test_open_menu_no_msg_id_returns_silently(
    session: RedisPotentialSession,
) -> None:
    counts = AsyncMock()
    await handle_open_filter_menu(
        _cb(),
        _state(),
        session=session,
        counts_reader=counts,
        list_fetcher=_list_fetcher(),
    )
    counts.compute_counts.assert_not_awaited()


async def test_open_menu_renders_with_no_active_filter(
    session: RedisPotentialSession,
    redis: FakeRedis,
) -> None:
    await _set_msg_id(redis, 42, 999)
    counts = AsyncMock()
    counts.compute_counts.return_value = dict.fromkeys(FilterCategory, 0)
    cb = _cb()

    await handle_open_filter_menu(
        cb,
        _state(),
        session=session,
        counts_reader=counts,
        list_fetcher=_list_fetcher(),
    )
    counts.compute_counts.assert_awaited_once_with(42)


# ---- pick category --------------------------------------------------------


async def test_pick_already_active_reenters_filter_menu(
    session: RedisPotentialSession,
    redis: FakeRedis,
) -> None:
    """S27 §1: tapping active filter re-renders filter keyboard (no popup)."""
    await _set_msg_id(redis, 42, 999)
    await session.save_ui_state(
        42,
        page=1,
        filter_key="track_a",
        opened_contact_id=None,
    )
    cb_data = PotFilterPick(category=FilterCategory.TRACK_A)
    ca = AsyncMock()
    ca.text = None
    counts = AsyncMock()
    counts.compute_counts.return_value = {
        **dict.fromkeys(FilterCategory, 0),
        FilterCategory.TRACK_A: 5,
    }
    fetcher = AsyncMock()
    fetcher.fetch_page.return_value = ListPageData(
        rows=(MagicMock(),),
        page=1,
        total_pages=1,
        total=1,
        filter=FilterCategory.TRACK_A,
        counts=dict.fromkeys(FilterCategory, 0),
    )

    await handle_pot_filter_pick(
        _cb(),
        cb_data,
        ca,
        session=session,
        counts_reader=counts,
        list_fetcher=fetcher,
    )
    assert ca.text is None
    counts.compute_counts.assert_awaited_once()
    fetcher.fetch_page.assert_awaited_once()


async def test_pick_count_zero_pops_alert(
    session: RedisPotentialSession,
) -> None:
    cb_data = PotFilterPick(category=FilterCategory.NEW)
    ca = AsyncMock()
    ca.text = None
    counts = AsyncMock()
    counts.compute_counts.return_value = dict.fromkeys(FilterCategory, 0)

    await handle_pot_filter_pick(
        _cb(),
        cb_data,
        ca,
        session=session,
        counts_reader=counts,
        list_fetcher=_list_fetcher(),
    )
    assert ca.text is not None
    assert "Нет кандидаток" in ca.text or "nomzod yo'q" in ca.text


async def test_pick_persists_filter_resets_page(
    session: RedisPotentialSession,
    redis: FakeRedis,
) -> None:
    await _set_msg_id(redis, 42, 999)
    await session.save_ui_state(
        42,
        page=5,
        filter_key=None,
        opened_contact_id=None,
    )
    cb_data = PotFilterPick(category=FilterCategory.NEW)
    ca = AsyncMock()
    ca.text = None
    counts = AsyncMock()
    counts.compute_counts.return_value = {
        **dict.fromkeys(FilterCategory, 0),
        FilterCategory.NEW: 3,
    }

    await handle_pot_filter_pick(
        _cb(),
        cb_data,
        ca,
        session=session,
        counts_reader=counts,
        list_fetcher=_list_fetcher(),
    )
    ui = await session.get_ui_state(42)
    assert ui["filter"] == "new"
    assert ui["page"] == 1


# ---- reset ----------------------------------------------------------------


async def test_reset_no_filter_pops_alert(
    session: RedisPotentialSession,
) -> None:
    ca = AsyncMock()
    ca.text = None

    await handle_pot_filter_reset(
        _cb(),
        ca,
        session=session,
        list_fetcher=_list_fetcher(),
    )
    assert ca.text is not None
    assert "Нечего" in ca.text or "tashlab yuborish" in ca.text.lower()


async def test_reset_clears_filter(
    session: RedisPotentialSession,
    redis: FakeRedis,
) -> None:
    await _set_msg_id(redis, 42, 999)
    await session.save_ui_state(
        42,
        page=2,
        filter_key="track_a",
        opened_contact_id=None,
    )
    ca = AsyncMock()
    ca.text = None

    await handle_pot_filter_reset(
        _cb(),
        ca,
        session=session,
        list_fetcher=_list_fetcher(),
    )
    ui = await session.get_ui_state(42)
    assert ui["filter"] is None
    assert ui["page"] == 1


# ---- back to list ---------------------------------------------------------


async def test_back_to_list_from_active_filter_clears_to_categories(
    session: RedisPotentialSession,
    redis: FakeRedis,
) -> None:
    """S48 Fix 2: filter active + no sub → clear filter, show overlay."""
    await _set_msg_id(redis, 42, 999)
    await session.save_ui_state(
        42,
        page=2,
        filter_key="new",
        opened_contact_id=None,
    )
    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = ListPageData(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=None,
        counts=dict.fromkeys(FilterCategory, 0),
        total_unfiltered=10,
    )

    counts_reader = AsyncMock()
    counts_reader.compute_counts.return_value = dict.fromkeys(FilterCategory, 0)

    await handle_pot_filter_back_to_list(
        _cb(),
        session=session,
        list_fetcher=list_fetcher,
        counts_reader=counts_reader,
    )
    list_fetcher.fetch_page.assert_awaited_once()
    kwargs = list_fetcher.fetch_page.await_args.kwargs
    assert kwargs["filter_"] is None
    assert kwargs["page"] == 1
    counts_reader.compute_counts.assert_awaited_once_with(42)


async def test_back_from_filter_without_sub_returns_to_categories(
    session: RedisPotentialSession,
    redis: FakeRedis,
) -> None:
    """S48 Fix 2: Назад with filter active but no sub → show 6-category overlay."""
    await _set_msg_id(redis, 42, 999)
    await session.save_ui_state(
        42,
        page=1,
        filter_key="track_b",
        opened_contact_id=None,
        sub_filter=None,
    )
    counts_reader = AsyncMock()
    counts_reader.compute_counts.return_value = {
        **dict.fromkeys(FilterCategory, 0),
        FilterCategory.TRACK_B: 3,
    }
    list_fetcher = _list_fetcher()

    await handle_pot_filter_back_to_list(
        _cb(),
        session=session,
        list_fetcher=list_fetcher,
        counts_reader=counts_reader,
    )

    ui = await session.get_ui_state(42)
    assert ui["filter"] is None, "filter must be cleared when going back to categories"
    assert ui["page"] == 1
    assert ui["search_query"] is None
    counts_reader.compute_counts.assert_awaited_once_with(42)


# ---- router smoke ---------------------------------------------------------


def test_router_can_be_created() -> None:
    router = create_filter_menu_router()
    assert router.name == "potential_pipeline_filter_menu"


def test_pot_filter_meta_open_round_trip() -> None:
    packed = PotFilterMeta(action=PotFilterAction.OPEN).pack()
    parsed = PotFilterMeta.unpack(packed)
    assert parsed.action == PotFilterAction.OPEN


def test_pot_filter_action_drift_lock() -> None:
    import inspect

    from potential.features.potential_pipeline.handlers import filter_menu

    src = inspect.getsource(filter_menu.create_filter_menu_router)
    missing = {
        member.name
        for member in PotFilterAction
        if f"PotFilterAction.{member.name}" not in src
    }
    assert not missing, (
        f"PotFilterAction members without registered handler in "
        f"create_filter_menu_router: {missing}"
    )
