"""Tests for DIF/Flight dispatch: no-date → picker, date exists → sub-card."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, Chat, Message, User
from aiogram.utils.callback_answer import CallbackAnswer
from fakeredis.aioredis import FakeRedis

from apps.potential.features.potential_pipeline.callbacks import CardAction, PotCard
from apps.potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_action,
)
from apps.potential.features.potential_pipeline.handlers.track_d.dif_ok_picker import (
    enter_dif_ok_picker,
)
from apps.potential.features.potential_pipeline.handlers.track_d.fly_ok_picker import (
    enter_fly_ok_picker,
)
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import CardMode, TrackStateKind
from apps.potential.models.track_state import (
    CokeState,
    DifPhase,
    DifTrackState,
    FlightPhase,
    OtherTrackState,
    PeriodState,
)
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.track_state.question_state import QuestionState


def test_enter_dif_ok_picker_is_callable() -> None:
    assert callable(enter_dif_ok_picker)


def test_enter_fly_ok_picker_is_callable() -> None:
    assert callable(enter_fly_ok_picker)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mk_cq(action: CardAction, bot: AsyncMock) -> CallbackQuery:
    msg = Message.model_construct(
        message_id=555,
        date=datetime(2026, 1, 1, tzinfo=UTC),
        chat=Chat(id=99, type="private"),
    )
    cq = CallbackQuery.model_construct(
        id="cb1",
        from_user=User(id=99, is_bot=False, first_name="x"),
        chat_instance="abc",
        data=PotCard(action=action).pack(),
        message=msg,
    )
    cq._bot = bot
    return cq


def _mk_card(
    *,
    dif_phase: DifPhase | None = None,
    flight_phase: FlightPhase | None = None,
) -> AsyncMock:
    card = AsyncMock()
    card.mode = CardMode.NORMAL
    card.contact.name = "Test"
    card.contact.age = None
    card.contact.city = None
    card.period = PeriodState()
    card.coke = CokeState()
    card.track_c = OtherTrackState(kind=TrackStateKind.EMPTY)
    card.track_d = DifTrackState(dif_phase=dif_phase, flight_phase=flight_phase)
    card.events = []
    card.age_block = None  # fix-3: no program/age block → DIF dispatch proceeds
    # ф6: the ДИФ/Вылет gate reads real folded doctor states — a plain surrogate
    # with no doctor history keeps both gates open (arming variant А).
    card.contact.program_type = "surrogate"
    card.doctor_1st = Doctor1stState()
    card.doctor_2nd = Doctor2ndState()
    # f9 §4.7: a real card carries a folded QuestionState — a bare MagicMock
    # attribute is truthy and would falsely trip the pre-entry full stop.
    card.question = QuestionState()
    return card


@pytest.fixture
async def session() -> RedisPotentialSession:
    redis = FakeRedis(decode_responses=True)
    s = RedisPotentialSession(redis)
    await s.save_ui_state(99, page=1, filter_key=None, opened_contact_id=42)
    return s


@pytest.fixture
async def fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99)
    return FSMContext(storage=storage, key=key)


# ---------------------------------------------------------------------------
# DIF dispatch tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("dif_phase", [None, "injected", "skipped"])
async def test_dif_no_rescheduled_dispatches_to_picker(
    dif_phase: DifPhase | None,
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    bot = AsyncMock()
    cb = _mk_cq(CardAction.DIF, bot)
    card = _mk_card(dif_phase=dif_phase)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    callback_answer = CallbackAnswer(answered=False)

    with patch(
        "apps.potential.features.potential_pipeline.handlers.track_d.dif_entry_picker.enter_dif_entry_picker",
        new_callable=AsyncMock,
    ) as mock_picker:
        await handle_pot_card_action(
            cb,
            PotCard(action=CardAction.DIF),
            callback_answer,
            fsm,
            session=session,
            list_fetcher=AsyncMock(),
            card_fetcher=card_fetcher,
        )
        mock_picker.assert_awaited_once()


async def test_dif_rescheduled_dispatches_to_subcard(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    bot = AsyncMock()
    cb = _mk_cq(CardAction.DIF, bot)
    card = _mk_card(dif_phase="rescheduled")
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    callback_answer = CallbackAnswer(answered=False)

    with patch(
        "apps.potential.features.potential_pipeline.handlers.track_d.dispatcher.fire_and_forget_sub_dif_render",
    ) as mock_render:
        await handle_pot_card_action(
            cb,
            PotCard(action=CardAction.DIF),
            callback_answer,
            fsm,
            session=session,
            list_fetcher=AsyncMock(),
            card_fetcher=card_fetcher,
        )
        mock_render.assert_called_once()


# ---------------------------------------------------------------------------
# FLIGHT dispatch tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("flight_phase", [None, "not_flown"])
async def test_flight_no_rescheduled_dispatches_to_picker(
    flight_phase: FlightPhase | None,
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    bot = AsyncMock()
    cb = _mk_cq(CardAction.FLIGHT, bot)
    card = _mk_card(flight_phase=flight_phase)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    callback_answer = CallbackAnswer(answered=False)

    with patch(
        "apps.potential.features.potential_pipeline.handlers.track_d.flight_entry_picker.enter_flight_entry_picker",
        new_callable=AsyncMock,
    ) as mock_picker:
        await handle_pot_card_action(
            cb,
            PotCard(action=CardAction.FLIGHT),
            callback_answer,
            fsm,
            session=session,
            list_fetcher=AsyncMock(),
            card_fetcher=card_fetcher,
        )
        mock_picker.assert_awaited_once()


async def test_flight_rescheduled_dispatches_to_subcard(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    bot = AsyncMock()
    cb = _mk_cq(CardAction.FLIGHT, bot)
    card = _mk_card(flight_phase="rescheduled")
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    callback_answer = CallbackAnswer(answered=False)

    with patch(
        "apps.potential.features.potential_pipeline.render.sub_final_new.fire_and_forget_sub_final_new_render",
    ) as mock_render:
        await handle_pot_card_action(
            cb,
            PotCard(action=CardAction.FLIGHT),
            callback_answer,
            fsm,
            session=session,
            list_fetcher=AsyncMock(),
            card_fetcher=card_fetcher,
        )
        mock_render.assert_called_once()
