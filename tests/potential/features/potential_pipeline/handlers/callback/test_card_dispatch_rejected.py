"""Regression test: CardAction.RETURN_TO_QUEUE in REJECTED mode -> popup, no flow.

Mirrors `test_card_exclusivity_popups.py` setup; verifies the REJECTED-mode
guard inserted in `handle_pot_card_action` for the RETURN_TO_QUEUE branch
(Phase S6 Phase 9).
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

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
from potential.models.enums import CardMode, TrackStateKind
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
    msg = Message.model_construct(
        message_id=123,
        date=0,
        chat=Chat(id=1, type="private"),
    )
    cq = CallbackQuery.model_construct(
        id="cb1",
        from_user=User(id=1, is_bot=False, first_name="x"),
        chat_instance="abc",
        data=PotCard(action=action).pack(),
        message=msg,
    )
    cq._bot = bot
    return cq


def _mk_card(*, mode: CardMode) -> AsyncMock:
    card = AsyncMock()
    card.mode = mode
    card.events = []
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card.track_b = AnalysisTrackState(kind=TrackStateKind.EMPTY)
    card.track_c = OtherTrackState(kind=TrackStateKind.EMPTY)
    return card


async def test_return_to_queue_in_rejected_mode_shows_popup(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    card = _mk_card(mode=CardMode.REJECTED)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    # S10: contact_id sourced from session.opened_contact_id, not FSM.
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)

    await handle_pot_card_action(
        _mk_cq(CardAction.RETURN_TO_QUEUE, fake_bot),
        PotCard(action=CardAction.RETURN_TO_QUEUE),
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
    assert (
        "врач" in ca.text
        or "shifokor" in ca.text
        or "архив" in ca.text
        or "arxiv" in ca.text
    )
    fake_bot.edit_message_text.assert_not_called()


async def test_return_to_queue_in_normal_mode_does_not_show_blocked_popup(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """NORMAL mode -> no REJECTED popup; flow entry is dispatched."""
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    card = _mk_card(mode=CardMode.NORMAL)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    # S10: contact_id sourced from session.opened_contact_id, not FSM.
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)

    enter_called: dict[str, bool] = {"called": False}

    async def fake_enter(*_: object, **__: object) -> None:
        enter_called["called"] = True

    monkeypatch.setattr(
        "potential.features.potential_pipeline.handlers.callback."
        "return_flow.enter_return_flow",
        fake_enter,
    )

    await handle_pot_card_action(
        _mk_cq(CardAction.RETURN_TO_QUEUE, fake_bot),
        PotCard(action=CardAction.RETURN_TO_QUEUE),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
        history_fetcher=AsyncMock(),
        settings=MagicMock(),
    )

    assert ca.text is None  # no popup
    assert enter_called["called"] is True
