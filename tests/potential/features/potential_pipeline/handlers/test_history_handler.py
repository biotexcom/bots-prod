"""S7: history handler tests — open + back."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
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
        id=eid, contact_id=42, event_type=et,
        payload={}, created_at=datetime(2026, 1, eid), created_by=10,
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


def _cb() -> MagicMock:
    user = MagicMock(id=42)
    cb = MagicMock(from_user=user)
    cb.bot = MagicMock()
    return cb


# ---- open -----------------------------------------------------------------


async def test_history_open_no_main_msg_id_returns_silently(
    trainee_session: RedisTraineeSession,
) -> None:
    history_fetcher = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_open(
        _cb(), ca,
        trainee_session=trainee_session,
        history_fetcher=history_fetcher,
    )
    history_fetcher.fetch_history.assert_not_awaited()
    assert ca.text is None


async def test_history_open_no_current_contact_returns_silently(
    trainee_session: RedisTraineeSession,
) -> None:
    await trainee_session.save_main_msg_id(42, 999)
    history_fetcher = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_open(
        _cb(), ca,
        trainee_session=trainee_session,
        history_fetcher=history_fetcher,
    )
    history_fetcher.fetch_history.assert_not_awaited()


async def test_history_open_empty_history_pops_alert(
    trainee_session: RedisTraineeSession,
) -> None:
    await trainee_session.save_main_msg_id(42, 999)
    await trainee_session.save_current_contact_id(42, 1)
    # Card with only ADDED_TO_PIPELINE -> is_history_visible == False.
    card = _card([_ev(1, EventType.ADDED_TO_PIPELINE)])
    history_fetcher = AsyncMock()
    history_fetcher.fetch_history.return_value = HistoryViewData(
        card=card, trainee_names={10: "Test"},
    )
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_open(
        _cb(), ca,
        trainee_session=trainee_session,
        history_fetcher=history_fetcher,
    )
    assert ca.text is not None
    assert "пустая" in ca.text or "bo'sh" in ca.text


async def test_history_open_real_events_renders_sub_history(
    trainee_session: RedisTraineeSession,
) -> None:
    await trainee_session.save_main_msg_id(42, 999)
    await trainee_session.save_current_contact_id(42, 1)
    card = _card([
        _ev(1, EventType.ADDED_TO_PIPELINE),
        _ev(2, EventType.ACTION_SCHEDULED),
    ])
    history_fetcher = AsyncMock()
    history_fetcher.fetch_history.return_value = HistoryViewData(
        card=card, trainee_names={10: "Test"},
    )
    ca = AsyncMock()
    ca.text = None
    cb = _cb()

    await handle_pot_history_open(
        cb, ca,
        trainee_session=trainee_session,
        history_fetcher=history_fetcher,
    )
    # No popup, fetch_history was called.
    history_fetcher.fetch_history.assert_awaited_once_with(
        contact_id=1, telegram_id=42,
    )


async def test_history_open_returns_none_pops_contact_not_found(
    trainee_session: RedisTraineeSession,
) -> None:
    """fetch_history returns None on race -> popup_contact_not_found."""
    await trainee_session.save_main_msg_id(42, 999)
    await trainee_session.save_current_contact_id(42, 1)
    history_fetcher = AsyncMock()
    history_fetcher.fetch_history.return_value = None
    ca = AsyncMock()
    ca.text = None
    await handle_pot_history_open(
        _cb(), ca,
        trainee_session=trainee_session,
        history_fetcher=history_fetcher,
    )
    assert ca.text is not None
