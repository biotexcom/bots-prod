"""Analyses blocking rules — coke requirement popups (§12)."""

from __future__ import annotations

from datetime import date, datetime
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, Chat, Message, User
from fakeredis.aioredis import FakeRedis

from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_action,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import CardMode, EventType, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    DifTrackState,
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


def _mk_cq(bot: AsyncMock) -> CallbackQuery:
    msg = Message.model_construct(
        message_id=123,
        date=0,
        chat=Chat(id=1, type="private"),
    )
    cq = CallbackQuery.model_construct(
        id="cb1",
        from_user=User(id=1, is_bot=False, first_name="x"),
        chat_instance="abc",
        data=PotCard(action=CardAction.ANALYSES).pack(),
        message=msg,
    )
    cq._bot = bot
    return cq


def _mk_card(
    *,
    track_a: PeriodTrackState | None = None,
    events: list[CandidateEvent] | None = None,
) -> AsyncMock:
    card = AsyncMock()
    card.mode = CardMode.NORMAL
    card.track_a = track_a or PeriodTrackState()
    card.track_b = AnalysisTrackState()
    card.track_c = OtherTrackState()
    card.track_d = DifTrackState()
    card.events = events or []
    card.finale_preconditions = AsyncMock()
    card.finale_preconditions.met = True
    return card


async def _run(
    card: AsyncMock,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> AsyncMock:
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)
    await handle_pot_card_action(
        _mk_cq(fake_bot),
        PotCard(action=CardAction.ANALYSES),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
        program_type_setter=AsyncMock(),
    )
    return ca


async def test_analyses_blocked_no_coke_popup(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    card = _mk_card(track_a=PeriodTrackState(kind=TrackStateKind.EMPTY))
    ca = await _run(card, session, trainee_session, fsm)
    assert ca.text == MainCardTemplates.popup_analyses_no_coke()


async def test_analyses_blocked_coke_too_early_popup(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    card = _mk_card(
        track_a=PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            coke_start=date(2026, 5, 1),
            coke_day=3,
        ),
    )
    ca = await _run(card, session, trainee_session, fsm)
    assert ca.text == MainCardTemplates.popup_analyses_coke_too_early()


async def test_analyses_allowed_coke_day_6(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    card = _mk_card(
        track_a=PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            coke_start=date(2026, 5, 1),
            coke_day=6,
        ),
    )
    ca = await _run(card, session, trainee_session, fsm)
    assert ca.text != MainCardTemplates.popup_analyses_no_coke()
    assert ca.text != MainCardTemplates.popup_analyses_coke_too_early()


async def test_analyses_bypasses_coke_gate_after_treatment(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    treatment_event = CandidateEvent(
        id=10,
        contact_id=1,
        event_type=EventType.ANALYSIS_RESULT,
        payload={"verdict": "treatment_needed"},
        created_at=datetime(2026, 4, 10),
        created_by=99,
    )
    card = _mk_card(
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        events=[treatment_event],
    )
    ca = await _run(card, session, trainee_session, fsm)
    assert ca.text != MainCardTemplates.popup_analyses_no_coke()
    assert ca.text != MainCardTemplates.popup_analyses_coke_too_early()
