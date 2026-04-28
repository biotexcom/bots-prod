"""S7: filter-menu handler tests — open / pick / reset / back-to-list.

Module-level handle_* helpers tested directly with AsyncMock deps. The
sibling-router registration is verified via the router smoke test below.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from fakeredis.aioredis import FakeRedis

from call_bot.repositories.redis_session import RedisTraineeSession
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

# ---- fixtures -------------------------------------------------------------


@pytest.fixture
async def session() -> RedisPotentialSession:
    return RedisPotentialSession(FakeRedis(decode_responses=True))


@pytest.fixture
async def trainee_session() -> RedisTraineeSession:
    return RedisTraineeSession(FakeRedis(decode_responses=True))


def _cb(*, action_data: str = "flm:open") -> MagicMock:
    user = MagicMock(id=42)
    cb = MagicMock(from_user=user, data=action_data)
    cb.bot = MagicMock()
    cb.bot.edit_message_text = AsyncMock()
    cb.bot.edit_message_reply_markup = AsyncMock()
    return cb


# ---- open menu ------------------------------------------------------------


async def test_open_menu_no_msg_id_returns_silently(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
) -> None:
    counts = AsyncMock()
    # No main_msg_id in trainee session -> handler logs warning, returns.
    await handle_open_filter_menu(
        _cb(),
        session=session,
        trainee_session=trainee_session,
        counts_reader=counts,
    )
    counts.compute_counts.assert_not_awaited()


async def test_open_menu_renders_with_no_active_filter(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
) -> None:
    await trainee_session.save_main_msg_id(42, 999)
    counts = AsyncMock()
    counts.compute_counts.return_value = dict.fromkeys(FilterCategory, 0)
    cb = _cb()

    await handle_open_filter_menu(
        cb,
        session=session,
        trainee_session=trainee_session,
        counts_reader=counts,
    )
    counts.compute_counts.assert_awaited_once_with(42)


# ---- pick category --------------------------------------------------------


async def test_pick_already_active_pops_alert(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
) -> None:
    await session.save_ui_state(
        42,
        page=1,
        filter_key="period",
        opened_contact_id=None,
    )
    cb_data = PotFilterPick(category=FilterCategory.PERIOD)
    ca = AsyncMock()
    ca.text = None
    counts = AsyncMock()

    await handle_pot_filter_pick(
        _cb(),
        cb_data,
        ca,
        session=session,
        trainee_session=trainee_session,
        counts_reader=counts,
    )
    assert ca.text is not None
    assert "уже выбран" in ca.text or "tanlangan" in ca.text
    counts.compute_counts.assert_not_awaited()


async def test_pick_count_zero_pops_alert(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
) -> None:
    cb_data = PotFilterPick(category=FilterCategory.TODAY_INBOX)
    ca = AsyncMock()
    ca.text = None
    counts = AsyncMock()
    counts.compute_counts.return_value = dict.fromkeys(FilterCategory, 0)

    await handle_pot_filter_pick(
        _cb(),
        cb_data,
        ca,
        session=session,
        trainee_session=trainee_session,
        counts_reader=counts,
    )
    assert ca.text is not None
    assert "Нет кандидаток" in ca.text or "nomzod yo'q" in ca.text


async def test_pick_persists_filter_resets_page(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
) -> None:
    await trainee_session.save_main_msg_id(42, 999)
    await session.save_ui_state(
        42,
        page=5,
        filter_key=None,
        opened_contact_id=None,
    )
    cb_data = PotFilterPick(category=FilterCategory.TODAY_INBOX)
    ca = AsyncMock()
    ca.text = None
    counts = AsyncMock()
    counts.compute_counts.return_value = {
        **dict.fromkeys(FilterCategory, 0),
        FilterCategory.TODAY_INBOX: 3,
    }

    await handle_pot_filter_pick(
        _cb(),
        cb_data,
        ca,
        session=session,
        trainee_session=trainee_session,
        counts_reader=counts,
    )
    ui = await session.get_ui_state(42)
    assert ui["filter"] == "today_inbox"
    assert ui["page"] == 1


# ---- reset ----------------------------------------------------------------


async def test_reset_no_filter_pops_alert(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
) -> None:
    ca = AsyncMock()
    ca.text = None
    counts = AsyncMock()

    await handle_pot_filter_reset(
        _cb(),
        ca,
        session=session,
        trainee_session=trainee_session,
        counts_reader=counts,
    )
    assert ca.text is not None
    assert "Нечего" in ca.text or "tashlab yuborish" in ca.text.lower()


async def test_reset_clears_filter(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
) -> None:
    await trainee_session.save_main_msg_id(42, 999)
    await session.save_ui_state(
        42,
        page=2,
        filter_key="period",
        opened_contact_id=None,
    )
    ca = AsyncMock()
    ca.text = None
    counts = AsyncMock()
    counts.compute_counts.return_value = dict.fromkeys(FilterCategory, 0)

    await handle_pot_filter_reset(
        _cb(),
        ca,
        session=session,
        trainee_session=trainee_session,
        counts_reader=counts,
    )
    ui = await session.get_ui_state(42)
    assert ui["filter"] is None
    assert ui["page"] == 1


# ---- back to list ---------------------------------------------------------


async def test_back_to_list_re_renders_with_active_filter(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
) -> None:
    await trainee_session.save_main_msg_id(42, 999)
    await session.save_ui_state(
        42,
        page=2,
        filter_key="today_inbox",
        opened_contact_id=None,
    )
    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = ListPageData(
        rows=(),
        page=1,
        total_pages=0,
        total=0,
        filter=FilterCategory.TODAY_INBOX,
        counts=dict.fromkeys(FilterCategory, 0),
        total_unfiltered=10,
    )

    await handle_pot_filter_back_to_list(
        _cb(),
        session=session,
        trainee_session=trainee_session,
        list_fetcher=list_fetcher,
    )
    list_fetcher.fetch_page.assert_awaited_once()
    kwargs = list_fetcher.fetch_page.await_args.kwargs
    assert kwargs["filter_"] == FilterCategory.TODAY_INBOX
    assert kwargs["page"] == 2


# ---- router smoke ---------------------------------------------------------


def test_router_can_be_created() -> None:
    """Smoke check: registration time without raising."""
    router = create_filter_menu_router()
    assert router.name == "potential_pipeline_filter_menu"


def test_pot_filter_meta_open_round_trip() -> None:
    packed = PotFilterMeta(action=PotFilterAction.OPEN).pack()
    parsed = PotFilterMeta.unpack(packed)
    assert parsed.action == PotFilterAction.OPEN


def test_pot_filter_action_drift_lock() -> None:
    """PM-S7-14: every PotFilterAction member must be referenced by name in
    `create_filter_menu_router`. Adding a new enum member without wiring up
    a handler would leak a CallbackData prefix that silently fails in prod.

    Source-level grep: robust to aiogram filter-internals changes, and the
    drift it catches is exactly the human mistake (added member, forgot to
    register handler).
    """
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
