"""S7: history handler tests — open + back."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from fakeredis.aioredis import FakeRedis

from call_bot.models.contact import Contact
from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.handlers.history import (
    handle_pot_history_back,
    handle_pot_history_open,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, EventType, TrackStateKind
from potential.models.history import HistoryViewData
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finale_preconditions import _NOT_MET


def _ev(eid: int, et: EventType) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=42,
        event_type=et,
        payload={},
        created_at=datetime(2026, 1, eid),
        created_by=10,
    )


def _card(events: list[CandidateEvent]) -> PotentialCardData:
    contact = Contact.model_construct(id=42, name="Test")
    return PotentialCardData(
        contact=contact,
        phones=[],
        events=events,
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
        finale_preconditions=_NOT_MET,
    )


@pytest.fixture
async def trainee_session() -> RedisTraineeSession:
    return RedisTraineeSession(FakeRedis(decode_responses=True))


@pytest.fixture
async def fsm_with_contact() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    state = FSMContext(storage=storage, key=key)
    await state.update_data(contact_id=1)
    return state


@pytest.fixture
async def fsm_empty() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    return FSMContext(storage=storage, key=key)


def _cb() -> MagicMock:
    user = MagicMock(id=42)
    cb = MagicMock(from_user=user)
    cb.bot = MagicMock()
    return cb


# ---- open -----------------------------------------------------------------


async def test_history_open_no_main_msg_id_pops_session_expired(
    trainee_session: RedisTraineeSession,
    fsm_with_contact: FSMContext,
) -> None:
    history_fetcher = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_open(
        _cb(),
        ca,
        fsm_with_contact,
        trainee_session=trainee_session,
        history_fetcher=history_fetcher,
    )
    history_fetcher.fetch_history.assert_not_awaited()
    assert ca.text is not None
    assert "Сессия" in ca.text or "Sessiya" in ca.text


async def test_history_open_no_fsm_contact_id_pops_session_expired(
    trainee_session: RedisTraineeSession,
    fsm_empty: FSMContext,
) -> None:
    """C1 fix: contact_id read from FSM (not RedisTraineeSession.current_contact_id).

    PII safety: prevents leaking obzvon-tab's last-opened contact's history
    into the потенциальные tab.
    """
    await trainee_session.save_main_msg_id(42, 999)
    history_fetcher = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_open(
        _cb(),
        ca,
        fsm_empty,
        trainee_session=trainee_session,
        history_fetcher=history_fetcher,
    )
    history_fetcher.fetch_history.assert_not_awaited()
    assert ca.text is not None


async def test_history_open_empty_history_pops_alert(
    trainee_session: RedisTraineeSession,
    fsm_with_contact: FSMContext,
) -> None:
    await trainee_session.save_main_msg_id(42, 999)
    card = _card([_ev(1, EventType.ADDED_TO_PIPELINE)])
    history_fetcher = AsyncMock()
    history_fetcher.fetch_history.return_value = HistoryViewData(
        card=card,
        trainee_names={10: "Test"},
    )
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_open(
        _cb(),
        ca,
        fsm_with_contact,
        trainee_session=trainee_session,
        history_fetcher=history_fetcher,
    )
    assert ca.text is not None
    assert "пустая" in ca.text or "bo'sh" in ca.text


async def test_history_open_real_events_renders_sub_history(
    trainee_session: RedisTraineeSession,
    fsm_with_contact: FSMContext,
) -> None:
    await trainee_session.save_main_msg_id(42, 999)
    card = _card(
        [
            _ev(1, EventType.ADDED_TO_PIPELINE),
            _ev(2, EventType.ACTION_SCHEDULED),
        ]
    )
    history_fetcher = AsyncMock()
    history_fetcher.fetch_history.return_value = HistoryViewData(
        card=card,
        trainee_names={10: "Test"},
    )
    ca = AsyncMock()
    ca.text = None

    await handle_pot_history_open(
        _cb(),
        ca,
        fsm_with_contact,
        trainee_session=trainee_session,
        history_fetcher=history_fetcher,
    )
    history_fetcher.fetch_history.assert_awaited_once_with(
        contact_id=1,
        telegram_id=42,
    )


async def test_history_open_returns_none_pops_contact_not_found(
    trainee_session: RedisTraineeSession,
    fsm_with_contact: FSMContext,
) -> None:
    """fetch_history returns None on race -> popup_contact_not_found."""
    await trainee_session.save_main_msg_id(42, 999)
    history_fetcher = AsyncMock()
    history_fetcher.fetch_history.return_value = None
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_open(
        _cb(),
        ca,
        fsm_with_contact,
        trainee_session=trainee_session,
        history_fetcher=history_fetcher,
    )
    assert ca.text is not None


# ---- back -----------------------------------------------------------------


async def test_history_back_no_main_msg_id_pops_session_expired(
    trainee_session: RedisTraineeSession,
    fsm_with_contact: FSMContext,
) -> None:
    card_fetcher = AsyncMock()
    settings = MagicMock()
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_back(
        _cb(),
        ca,
        fsm_with_contact,
        trainee_session=trainee_session,
        card_fetcher=card_fetcher,
        settings=settings,
    )
    card_fetcher.fetch_card.assert_not_awaited()
    assert ca.text is not None


async def test_history_back_no_fsm_contact_id_pops_session_expired(
    trainee_session: RedisTraineeSession,
    fsm_empty: FSMContext,
) -> None:
    await trainee_session.save_main_msg_id(42, 999)
    card_fetcher = AsyncMock()
    settings = MagicMock()
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_back(
        _cb(),
        ca,
        fsm_empty,
        trainee_session=trainee_session,
        card_fetcher=card_fetcher,
        settings=settings,
    )
    card_fetcher.fetch_card.assert_not_awaited()
    assert ca.text is not None


async def test_history_back_card_deleted_race_pops_contact_not_found(
    trainee_session: RedisTraineeSession,
    fsm_with_contact: FSMContext,
) -> None:
    """safe_fetch_card returns None on ContactNotFoundError -> popup."""
    from call_bot.errors import ContactNotFoundError

    await trainee_session.save_main_msg_id(42, 999)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.side_effect = ExceptionGroup(
        "tg",
        [ContactNotFoundError(contact_id=1)],
    )
    settings = MagicMock()
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_back(
        _cb(),
        ca,
        fsm_with_contact,
        trainee_session=trainee_session,
        card_fetcher=card_fetcher,
        settings=settings,
    )
    assert ca.text is not None


async def test_history_back_happy_path_renders_main_card(
    trainee_session: RedisTraineeSession,
    fsm_with_contact: FSMContext,
) -> None:
    await trainee_session.save_main_msg_id(42, 999)
    card = _card([_ev(1, EventType.ADDED_TO_PIPELINE)])
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = card
    settings = MagicMock()
    settings.call.webapp_url = "https://example.test/webapp"
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_back(
        _cb(),
        ca,
        fsm_with_contact,
        trainee_session=trainee_session,
        card_fetcher=card_fetcher,
        settings=settings,
    )
    card_fetcher.fetch_card.assert_awaited_once_with(
        contact_id=1,
        telegram_id=42,
    )
    # No popup on happy path.
    assert ca.text is None
