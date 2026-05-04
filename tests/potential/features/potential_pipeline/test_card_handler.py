"""PotCard handlers -- BACK_TO_LIST wires list render, all others pop dev-alert."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, User
from fakeredis.aioredis import FakeRedis

from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.callbacks import (
    CardAction,
    PotCard,
)
from potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_action,
)
from potential.features.potential_pipeline.render.list_view import (
    drain_pending_list_renders,
)
from potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow, ListPageData
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.repositories.redis_potential_session import RedisPotentialSession


@pytest.fixture
async def session() -> RedisPotentialSession:
    return RedisPotentialSession(FakeRedis(decode_responses=True))


@pytest.fixture
async def trainee_session() -> RedisTraineeSession:
    return RedisTraineeSession(FakeRedis(decode_responses=True))


@pytest.fixture
async def fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=1, user_id=1)
    return FSMContext(storage=storage, key=key)


def _mk_cq(action: CardAction, bot: AsyncMock) -> CallbackQuery:
    cq = CallbackQuery.model_construct(
        id="cb1",
        from_user=User(id=1, is_bot=False, first_name="x"),
        chat_instance="abc",
        data=PotCard(action=action).pack(),
    )
    cq._bot = bot
    return cq


async def test_return_to_queue_no_session_contact_id_pops_session_expired(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    """S10: when `opened_contact_id` is absent from RedisPotentialSession,
    every non-BACK_TO_LIST action surfaces `popup_session_expired` instead
    of silently returning. Pre-S10 this branch read FSM and silently
    warned-and-returned; the new behaviour is louder + recoverable.
    """
    from potential.features.potential_pipeline.templates.main_card import (
        MainCardTemplates,
    )

    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    # session.opened_contact_id is None (default) -> popup_session_expired.
    await handle_pot_card_action(
        _mk_cq(CardAction.RETURN_TO_QUEUE, fake_bot),
        PotCard(action=CardAction.RETURN_TO_QUEUE),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=AsyncMock(),
        history_fetcher=AsyncMock(),
        settings=MagicMock(),
    )
    assert ca.text == MainCardTemplates.popup_session_expired()


async def test_archive_action_with_no_session_contact_id_pops_session_expired(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    """S10: ARCHIVE click with empty session -> popup_session_expired."""
    from potential.features.potential_pipeline.templates.main_card import (
        MainCardTemplates,
    )

    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    await handle_pot_card_action(
        _mk_cq(CardAction.ARCHIVE, fake_bot),
        PotCard(action=CardAction.ARCHIVE),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=AsyncMock(),
        history_fetcher=AsyncMock(),
        settings=MagicMock(),
    )
    assert ca.text == MainCardTemplates.popup_session_expired()


async def test_history_action_with_no_main_msg_id_pops_session_expired(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    """S7: HISTORY wires the real handler. No main_msg_id -> session_expired
    popup. After S10 we seed session.opened_contact_id so the test exercises
    the main_msg_id guard specifically (not the new top-level guard).
    """
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    history_fetcher = AsyncMock()
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)
    await handle_pot_card_action(
        _mk_cq(CardAction.HISTORY, fake_bot),
        PotCard(action=CardAction.HISTORY),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=AsyncMock(),
        history_fetcher=history_fetcher,
        settings=MagicMock(),
    )
    history_fetcher.fetch_history.assert_not_awaited()
    assert ca.text is not None


@pytest.mark.parametrize(
    "action",
    [
        CardAction.PERIOD,
        CardAction.ANALYSES,
        CardAction.OTHER,
        CardAction.FINAL,
    ],
)
async def test_mode_guard_blocks_doctor_rejected_track_actions(
    action: CardAction,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    """S14 Phase 5 — track-action click on a doctor-rejected card pops the
    `popup_track_blocked_rejected` toast.

    Detection switched from `card.mode == REJECTED` (Task 5.5) to track-state
    (Track B `CLOSED_NEGATIVE` substage `doctor_1st`). IN_PROGRAM /
    NOT_JOINED guards retired in Tasks 5.3 / 5.4 (contacts filter out of
    the active list — stale-keyboard click unreachable).
    """
    from potential.models.enums import TrackStateKind
    from potential.models.track_state import (
        AnalysisTrackState,
        OtherTrackState,
        PeriodTrackState,
    )

    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    card = AsyncMock()
    card.mode = CardMode.REJECTED  # consumed by the structlog event payload
    card.track_a = PeriodTrackState()
    card.track_b = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        substage="doctor_1st",
        verdict="rejected",
    )
    card.track_c = OtherTrackState()
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    # S10: contact_id is sourced from session.opened_contact_id, not FSM.
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)

    await handle_pot_card_action(
        _mk_cq(action, fake_bot),
        PotCard(action=action),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
        history_fetcher=AsyncMock(),
        settings=MagicMock(),
    )
    assert ca.text is not None
    assert "отказ врача" in ca.text


async def test_back_to_list_renders_list(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    await trainee_session.save_main_msg_id(1, 123)
    await session.save_ui_state(
        1,
        page=2,
        filter_key=None,
        opened_contact_id=42,
    )
    fake_bot = AsyncMock()

    empty_row = CandidateRow(
        id=1,
        name="x",
        pipeline_added_at=datetime(2026, 4, 1),
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, -1),
    )
    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = ListPageData(
        rows=(empty_row,),
        page=2,
        total_pages=3,
        total=25,
        filter=None,
        counts={},
    )

    await handle_pot_card_action(
        _mk_cq(CardAction.BACK_TO_LIST, fake_bot),
        PotCard(action=CardAction.BACK_TO_LIST),
        AsyncMock(),
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=list_fetcher,
        card_fetcher=AsyncMock(),
        history_fetcher=AsyncMock(),
        settings=MagicMock(),
    )
    list_fetcher.fetch_page.assert_awaited_once_with(
        1,
        filter_=None,
        page=2,
    )
    await drain_pending_list_renders()


async def test_back_to_list_no_msg_id_returns_early(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    # Seed UI state with page but NO msg_id.
    await session.save_ui_state(
        1,
        page=2,
        filter_key=None,
        opened_contact_id=42,
    )
    fake_bot = AsyncMock()
    list_fetcher = AsyncMock()

    await handle_pot_card_action(
        _mk_cq(CardAction.BACK_TO_LIST, fake_bot),
        PotCard(action=CardAction.BACK_TO_LIST),
        AsyncMock(),
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=list_fetcher,
        card_fetcher=AsyncMock(),
        history_fetcher=AsyncMock(),
        settings=MagicMock(),
    )
    assert await fsm.get_state() is None
    list_fetcher.fetch_page.assert_not_awaited()


# S7: handle_pot_filter_stub removed -- filter menu is now wired via
# create_filter_menu_router (Task 7). See test_filter_menu_handlers.py for
# coverage of the open-menu / pick / reset / back-to-list handlers.


async def test_card_action_reads_contact_id_from_session_after_fsm_clear(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    """S10 regression: PotCard.HISTORY click after `state.clear()` must
    read `opened_contact_id` from RedisPotentialSession (set on
    PotListOpen), NOT from FSM (which a compound-flow SAVE wipes).

    Pre-S10 this would fail: FSM is empty -> `popup_session_expired`.
    Post-S10: session-backed read -> dispatch fires -> history fetch attempted.
    """
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    tid = 1

    # 1. Simulate `PotListOpen` having persisted opened_contact_id=42.
    await session.save_ui_state(tid, page=1, filter_key=None, opened_contact_id=42)
    # 2. Simulate compound flow's `state.clear()` -- FSM is empty.
    await fsm.clear()
    # 3. main_msg_id seeded so history handler proceeds past its msg_id guard.
    await trainee_session.save_main_msg_id(tid, 999)

    history_fetcher = AsyncMock()
    # Returning None forces the "contact_not_found" popup branch -- that's
    # fine; we ONLY want to assert we got past the contact_id resolution
    # gate (i.e. NOT `popup_session_expired`).
    history_fetcher.fetch_history.return_value = None

    await handle_pot_card_action(
        _mk_cq(CardAction.HISTORY, fake_bot),
        PotCard(action=CardAction.HISTORY),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=AsyncMock(),
        history_fetcher=history_fetcher,
        settings=MagicMock(),
    )

    from potential.features.potential_pipeline.templates.main_card import (
        MainCardTemplates,
    )

    assert ca.text != MainCardTemplates.popup_session_expired(), (
        "PotCard handler must read opened_contact_id from RedisPotentialSession, "
        "not from FSM. The current value indicates the bug is still live."
    )
    history_fetcher.fetch_history.assert_awaited_once_with(
        contact_id=42, telegram_id=tid
    )
