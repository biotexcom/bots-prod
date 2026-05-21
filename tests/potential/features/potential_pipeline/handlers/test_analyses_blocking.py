"""Analyses blocking: max-2 and exclusivity remain (S23a removed coke gate)."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, Chat, Message, User
from fakeredis.aioredis import FakeRedis

from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_action,
)
from potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.repositories.redis_potential_session import RedisPotentialSession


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
    period: PeriodState | None = None,
    coke: CokeState | None = None,
) -> AsyncMock:
    card = AsyncMock()
    card.mode = CardMode.NORMAL
    card.period = period or PeriodState()
    card.coke = coke or CokeState()
    card.track_b = AnalysisTrackState(kind=TrackStateKind.EMPTY)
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
        program_type_setter=AsyncMock(),
        settings=_settings(),
    )
    return ca


def _settings() -> MagicMock:
    s = MagicMock()
    s.call.webapp_url = "https://example.test"
    return s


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
