"""Analyses blocking: max-2 and exclusivity remain (S23a removed coke gate)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, Chat, Message, User
from fakeredis.aioredis import FakeRedis

from apps.potential.features.potential_pipeline.callbacks import CardAction, PotCard
from apps.potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_action,
)
from apps.potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.track_state.question_state import QuestionState


@pytest.fixture
async def session() -> RedisPotentialSession:
    return RedisPotentialSession(FakeRedis(decode_responses=True))


@pytest.fixture
async def fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=1, user_id=1)
    return FSMContext(storage=storage, key=key)


def _mk_cq(bot: AsyncMock) -> CallbackQuery:
    msg = Message.model_construct(
        message_id=123,
        date=datetime(2026, 1, 1, tzinfo=UTC),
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
    period: PeriodState | None = None,
    coke: CokeState | None = None,
) -> AsyncMock:
    card = AsyncMock()
    card.mode = CardMode.NORMAL
    card.period = period or PeriodState()
    card.coke = coke or CokeState()
    card.track_c = OtherTrackState(kind=TrackStateKind.EMPTY)
    card.track_d = DifTrackState()
    card.events = []
    card.phones = [AsyncMock()]
    card.contact.id = 42
    card.contact.name = "Test"
    card.contact.age = 35
    card.contact.city = "Москва"
    card.contact.program_type = "surrogate"
    card.analyses.kind = TrackBStageKind.EMPTY
    card.finale_preconditions = AsyncMock()
    card.finale_preconditions.met = True
    # f9 §4.7: a real card carries a folded QuestionState — a bare MagicMock
    # attribute is truthy and would falsely trip the pre-entry full stop.
    card.question = QuestionState()
    return card


async def _run(
    card: AsyncMock,
    session: RedisPotentialSession,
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
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
    )
    return ca


async def test_analyses_no_coke_gate_s23a(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    """S23a §3: no coke gate — analyses accessible without active coke."""
    card = _mk_card(period=PeriodState(), coke=CokeState())
    ca = await _run(card, session, fsm)
    assert ca.text is None


async def test_analyses_no_early_coke_gate_s23a(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    """S23a §3: no coke day minimum — analyses accessible with early coke."""
    card = _mk_card(
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1), coke_day=3),
    )
    ca = await _run(card, session, fsm)
    assert ca.text is None


async def test_analyses_allowed_coke_day_6(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    card = _mk_card(
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1), coke_day=6),
    )
    ca = await _run(card, session, fsm)
    assert ca.text is None
