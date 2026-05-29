"""Handlers: list page + open card -- direct invocation of module-level helpers."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, User
from fakeredis.aioredis import FakeRedis

from call_bot.models.contact import Contact
from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.callbacks import (
    PotListOpen,
    PotListPage,
)
from potential.features.potential_pipeline.handlers.list import (
    handle_pot_list_open,
    handle_pot_list_page,
    handle_pot_refresh,
)
from potential.features.potential_pipeline.render.list_view import (
    drain_pending_list_renders,
)
from potential.features.potential_pipeline.render.main_card import (
    drain_pending_card_renders,
)
from potential.features.potential_pipeline.states import CardSG
from potential.models.card_data import PotentialCardData
from potential.models.enums import (
    CardMode,
    FilterCategory,
    PriorityGroup,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow, ListPageData
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)
from potential.repositories.redis_potential_session import RedisPotentialSession


def _empty_page(page: int = 1) -> ListPageData:
    return ListPageData(
        rows=(),
        page=page,
        total_pages=0,
        total=0,
        filter=None,
        counts={},
    )


def _page_with_one(contact_id: int = 42) -> ListPageData:
    row = CandidateRow(
        id=contact_id,
        name="Маша",
        pipeline_added_at=datetime(2026, 4, 1),
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, -contact_id),
    )
    return ListPageData(
        rows=(row,),
        page=1,
        total_pages=1,
        total=1,
        filter=None,
        counts={},
    )


def _mk_card(contact_id: int = 42) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=contact_id,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def session(redis: FakeRedis) -> RedisPotentialSession:
    return RedisPotentialSession(redis)


@pytest.fixture
def trainee_session(redis: FakeRedis) -> RedisTraineeSession:
    return RedisTraineeSession(redis)


@pytest.fixture
def fake_bot() -> AsyncMock:
    m = AsyncMock()
    m.edit_message_text.return_value = None
    return m


@pytest.fixture
async def fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=1, user_id=1)
    return FSMContext(storage=storage, key=key)


def _mk_cq(
    *,
    callback_data: str,
    telegram_id: int,
    bot: AsyncMock,
) -> CallbackQuery:
    cq = CallbackQuery.model_construct(
        id="cb1",
        from_user=User(id=telegram_id, is_bot=False, first_name="x"),
        chat_instance="abc",
        data=callback_data,
    )
    cq._bot = bot
    return cq


async def test_pot_list_page_dead_end_sentinel_pops_alert(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
) -> None:
    """Phase S11: page<=0 → dead-end popup, no fetch."""
    await trainee_session.save_main_msg_id(1, 123)
    list_fetcher = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    await handle_pot_list_page(
        _mk_cq(
            callback_data=PotListPage(page=0).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListPage(page=0),
        ca,
        session=session,
        list_fetcher=list_fetcher,
    )

    list_fetcher.fetch_page.assert_not_awaited()
    assert ca.text is not None


async def test_pot_list_page_happy_path_fires_render(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
) -> None:
    await trainee_session.save_main_msg_id(1, 123)
    # Seed the persisted filter + search so we can assert they flow through the
    # single get_handler_state pipeline read into fetch_page (S63). Without this
    # a mutation passing filter_=None/search_query=None would survive.
    await session.save_ui_state(
        1,
        page=1,
        filter_key="track_a",
        opened_contact_id=None,
        search_query="masha",
    )
    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = _page_with_one()

    await handle_pot_list_page(
        _mk_cq(
            callback_data=PotListPage(page=1).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListPage(page=1),
        AsyncMock(),
        session=session,
        list_fetcher=list_fetcher,
    )
    await drain_pending_list_renders()
    fake_bot.edit_message_text.assert_awaited()
    list_fetcher.fetch_page.assert_awaited_once_with(
        1,
        filter_=FilterCategory.TRACK_A,
        page=1,
        search_query="masha",
    )


async def test_pot_list_page_no_msg_id_returns_early(
    session: RedisPotentialSession,
    fake_bot: AsyncMock,
) -> None:
    # No save_main_msg_id call -> None.
    list_fetcher = AsyncMock()
    await handle_pot_list_page(
        _mk_cq(
            callback_data=PotListPage(page=1).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListPage(page=1),
        AsyncMock(),
        session=session,
        list_fetcher=list_fetcher,
    )
    list_fetcher.fetch_page.assert_not_awaited()


async def test_pot_list_open_stores_contact_id_in_fsm(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
    fsm: FSMContext,
) -> None:
    await trainee_session.save_main_msg_id(1, 123)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = _mk_card(contact_id=42)

    ca = AsyncMock()
    ca.text = None

    await handle_pot_list_open(
        _mk_cq(
            callback_data=PotListOpen(contact_id=42).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListOpen(contact_id=42),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        card_fetcher=card_fetcher,
        settings=MagicMock(),
        main_msg=AsyncMock(),
    )
    await drain_pending_card_renders()

    assert await fsm.get_state() == CardSG.viewing.state
    data = await fsm.get_data()
    assert data["contact_id"] == 42


async def test_pot_list_open_no_msg_id_returns_early(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
    fsm: FSMContext,
) -> None:
    # No save_main_msg_id -> None.
    card_fetcher = AsyncMock()

    await handle_pot_list_open(
        _mk_cq(
            callback_data=PotListOpen(contact_id=42).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListOpen(contact_id=42),
        AsyncMock(),
        fsm,
        session=session,
        trainee_session=trainee_session,
        card_fetcher=card_fetcher,
        settings=MagicMock(),
        main_msg=AsyncMock(),
    )
    card_fetcher.fetch_card.assert_not_awaited()
    assert await fsm.get_state() is None


async def test_pot_list_open_contact_not_found_shows_popup(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
    fsm: FSMContext,
) -> None:
    from call_bot.errors import ContactNotFoundError

    await trainee_session.save_main_msg_id(1, 123)
    card_fetcher = AsyncMock()

    async def raise_missing(*_a: object, **_kw: object) -> None:
        raise ExceptionGroup("miss", [ContactNotFoundError(contact_id=42)])

    card_fetcher.fetch_card.side_effect = raise_missing

    ca = AsyncMock()
    ca.text = None

    await handle_pot_list_open(
        _mk_cq(
            callback_data=PotListOpen(contact_id=42).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListOpen(contact_id=42),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        card_fetcher=card_fetcher,
        settings=MagicMock(),
        main_msg=AsyncMock(),
    )

    assert ca.text is not None
    assert "не найдена" in ca.text or "topilmadi" in ca.text
    fake_bot.edit_message_text.assert_not_awaited()


# ============ Phase S11: dead-end pagination per-sentinel ==================


@pytest.mark.parametrize(
    ("sentinel", "marker_ru"),
    [
        (0, "первой"),
        (-1, "первая страница"),
        (-2, "последняя страница"),
        (-3, "последней"),
    ],
)
async def test_each_dead_end_sentinel_pops_distinct_text(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
    sentinel: int,
    marker_ru: str,
) -> None:
    """PM-S11-3 / spec §2.2: each of the 4 sentinels has a distinct popup."""
    await trainee_session.save_main_msg_id(1, 123)
    list_fetcher = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    await handle_pot_list_page(
        _mk_cq(
            callback_data=PotListPage(page=sentinel).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListPage(page=sentinel),
        ca,
        session=session,
        list_fetcher=list_fetcher,
    )

    list_fetcher.fetch_page.assert_not_awaited()
    assert ca.text is not None
    assert marker_ru in ca.text


# ============ Phase S11: handle_pot_refresh ================================


async def test_pot_refresh_no_msg_id_pops_session_expired(
    session: RedisPotentialSession,
    fake_bot: AsyncMock,
) -> None:
    """Silent-failure fix: missing main_msg_id surfaces popup, not silent."""
    list_fetcher = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    await handle_pot_refresh(
        _mk_cq(callback_data="r", telegram_id=1, bot=fake_bot),
        ca,
        AsyncMock(),
        session=session,
        list_fetcher=list_fetcher,
    )

    list_fetcher.fetch_page.assert_not_awaited()
    assert ca.text is not None


async def test_pot_refresh_persists_clamped_page_from_service(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
) -> None:
    """PM-S11-21: refresh re-fetches via fetch_page; whatever clamp the
    service applies must land back in Redis."""
    await trainee_session.save_main_msg_id(1, 123)
    await session.save_ui_state(1, page=99, filter_key=None, opened_contact_id=None)
    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = _page_with_one()  # page=1 in fixture

    await handle_pot_refresh(
        _mk_cq(callback_data="r", telegram_id=1, bot=fake_bot),
        AsyncMock(),
        AsyncMock(),
        session=session,
        list_fetcher=list_fetcher,
    )
    await drain_pending_list_renders()

    ui = await session.get_ui_state(1)
    assert ui["page"] == 1
    assert ui["opened_contact_id"] is None


async def test_pot_refresh_legacy_filter_canonicalised(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
) -> None:
    """PM-S11-9 / silent-failure fix #2: legacy filter values get rewritten
    to canonical or None on the next save_ui_state — preventing repeat
    WARN logs on every refresh click."""
    await trainee_session.save_main_msg_id(1, 123)
    # Persist a value that parse_filter_or_default returns None for
    # ("other" → None per filter_migration._LEGACY_TO_NEW).
    await session.save_ui_state(1, page=1, filter_key="other", opened_contact_id=None)
    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = _page_with_one()

    await handle_pot_refresh(
        _mk_cq(callback_data="r", telegram_id=1, bot=fake_bot),
        AsyncMock(),
        AsyncMock(),
        session=session,
        list_fetcher=list_fetcher,
    )
    await drain_pending_list_renders()

    ui = await session.get_ui_state(1)
    assert ui["filter"] is None
