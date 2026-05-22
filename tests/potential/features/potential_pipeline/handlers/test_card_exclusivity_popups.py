"""S6 Phase 2: card-action exclusivity popups -- Track C vs Tracks A/B.

Matrix-driven test: build a card with specific track-state kinds, click an
action, and assert the resulting popup (or no popup) matches the expected
exclusivity outcome.
"""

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
from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.treatment_state import TreatmentState
from potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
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


def _map_track_a_kind(kind: TrackStateKind) -> tuple[PeriodState, CokeState]:
    from potential.models.period_enums import CokeKind, PeriodKind

    mapping: dict[TrackStateKind, tuple[PeriodState, CokeState]] = {
        TrackStateKind.EMPTY: (PeriodState(), CokeState()),
        TrackStateKind.WAITING_PERIOD: (
            PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20)),
            CokeState(),
        ),
        TrackStateKind.COKE_ACTIVE: (
            PeriodState(kind=PeriodKind.STARTED),
            CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=date(2026, 5, 1),
                coke_day=5,
            ),
        ),
        TrackStateKind.WAITING_COKE: (
            PeriodState(kind=PeriodKind.STARTED),
            CokeState(),
        ),
        TrackStateKind.CLOSED_SUCCESS: (
            PeriodState(kind=PeriodKind.STARTED),
            CokeState(kind=CokeKind.FINISHED, closed_at=date(2026, 5, 20)),
        ),
        TrackStateKind.CLOSED_NEGATIVE: (
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 20)),
            CokeState(),
        ),
    }
    return mapping.get(kind, (PeriodState(), CokeState()))


def _mk_card(
    *,
    track_a_kind: TrackStateKind,
    track_b_kind: TrackStateKind,
    track_c_kind: TrackStateKind,
    track_d: DifTrackState | None = None,
) -> AsyncMock:
    """Build a NORMAL-mode PotentialCardData stand-in with real TrackStates."""
    card = AsyncMock()
    card.mode = CardMode.NORMAL
    card.contact.name = "Test"
    card.contact.age = None
    card.contact.city = None
    period, coke = _map_track_a_kind(track_a_kind)
    card.period = period
    card.coke = coke
    analyses_kind = TrackBStageKind.EMPTY
    treatment_kind = TrackBStageKind.EMPTY
    if track_b_kind == TrackStateKind.ANALYSIS_ACTIVE:
        analyses_kind = TrackBStageKind.ACTIVE
    elif track_b_kind == TrackStateKind.TREATMENT_ACTIVE:
        treatment_kind = TrackBStageKind.ACTIVE
    card.track_b = AnalysisTrackState(
        kind=track_b_kind,
        analyses_kind=analyses_kind,
        treatment_kind=treatment_kind,
    )
    card.analyses = AnalysesState(kind=analyses_kind)
    card.treatment = TreatmentState(kind=treatment_kind)
    card.doctor_1st = Doctor1stState()
    card.doctor_2nd = Doctor2ndState()
    card.track_c = OtherTrackState(kind=track_c_kind)
    card.track_d = track_d or DifTrackState()
    card.events = []
    card.finale_preconditions = AsyncMock()
    card.finale_preconditions.met = True
    return card


def _settings() -> MagicMock:
    s = MagicMock()
    s.call.webapp_url = "https://example.test"
    return s


@pytest.mark.parametrize(
    ("track_a_kind", "track_b_kind", "track_c_kind", "click_action", "expected_popup"),
    [
        # OTHER click -- Track A active blocks Track C
        (
            TrackStateKind.WAITING_PERIOD,
            TrackStateKind.EMPTY,
            TrackStateKind.EMPTY,
            CardAction.OTHER,
            "popup_other_blocked_by_active_tracks",
        ),
        # OTHER click -- Track B active blocks Track C
        (
            TrackStateKind.EMPTY,
            TrackStateKind.ANALYSIS_ACTIVE,
            TrackStateKind.EMPTY,
            CardAction.OTHER,
            "popup_other_blocked_by_active_tracks",
        ),
        # OTHER click -- Track A AND Track B active block Track C
        (
            TrackStateKind.WAITING_PERIOD,
            TrackStateKind.ANALYSIS_ACTIVE,
            TrackStateKind.EMPTY,
            CardAction.OTHER,
            "popup_other_blocked_by_active_tracks",
        ),
        # PERIOD click -- Track C active blocks Track A
        (
            TrackStateKind.EMPTY,
            TrackStateKind.EMPTY,
            TrackStateKind.OTHER_ACTIVE,
            CardAction.PERIOD,
            "popup_track_blocked_by_other",
        ),
        # ANALYSES click -- Track C active blocks Track B
        (
            TrackStateKind.EMPTY,
            TrackStateKind.EMPTY,
            TrackStateKind.OTHER_ACTIVE,
            CardAction.ANALYSES,
            "popup_track_blocked_by_other",
        ),
        # OTHER click -- both A/B closed, Track C empty -> NO exclusivity popup;
        # Phase 3-4 dispatches into the Track C compound flow (no popup text).
        (
            TrackStateKind.CLOSED_SUCCESS,
            TrackStateKind.CLOSED_NEGATIVE,
            TrackStateKind.EMPTY,
            CardAction.OTHER,
            None,
        ),
        # OTHER click -- all empty -> NO exclusivity popup; dispatches into flow.
        (
            TrackStateKind.EMPTY,
            TrackStateKind.EMPTY,
            TrackStateKind.EMPTY,
            CardAction.OTHER,
            None,
        ),
    ],
)
async def test_card_exclusivity_popup_matrix(
    track_a_kind: TrackStateKind,
    track_b_kind: TrackStateKind,
    track_c_kind: TrackStateKind,
    click_action: CardAction,
    expected_popup: str | None,
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    card = _mk_card(
        track_a_kind=track_a_kind,
        track_b_kind=track_b_kind,
        track_c_kind=track_c_kind,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    # S10: contact_id sourced from session.opened_contact_id, not FSM.
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)

    await handle_pot_card_action(
        _mk_cq(click_action, fake_bot),
        PotCard(action=click_action),
        ca,
        fsm,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
        program_type_setter=AsyncMock(),
        settings=_settings(),
    )

    if expected_popup == "popup_other_blocked_by_active_tracks":
        assert ca.text is not None
        assert "закрой активные" in ca.text or "faol harakatlarni" in ca.text
    elif expected_popup == "popup_track_blocked_by_other":
        assert ca.text is not None
        assert "Сначала закрой" in ca.text or "Avval" in ca.text
        assert "Другое" in ca.text or "Boshqa" in ca.text
    else:
        # No exclusivity popup -- Phase 3-4 dispatches into the Track C
        # compound flow, which edits the message instead of setting popup text.
        assert ca.text is None


async def test_card_fetcher_called_exactly_once_per_action(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    """handlers.md §35 invariant: ONE fetch_card per click."""
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    card = _mk_card(
        track_a_kind=TrackStateKind.EMPTY,
        track_b_kind=TrackStateKind.EMPTY,
        track_c_kind=TrackStateKind.OTHER_ACTIVE,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    # S10: contact_id sourced from session.opened_contact_id, not FSM.
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)

    await handle_pot_card_action(
        _mk_cq(CardAction.PERIOD, fake_bot),
        PotCard(action=CardAction.PERIOD),
        ca,
        fsm,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
        program_type_setter=AsyncMock(),
        settings=_settings(),
    )
    assert card_fetcher.fetch_card.await_count == 1


async def test_other_click_with_track_a_coke_active_blocks(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    """COKE_ACTIVE is also an active state and must block OTHER click."""
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    card = _mk_card(
        track_a_kind=TrackStateKind.COKE_ACTIVE,
        track_b_kind=TrackStateKind.EMPTY,
        track_c_kind=TrackStateKind.EMPTY,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    # S10: contact_id sourced from session.opened_contact_id, not FSM.
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)

    await handle_pot_card_action(
        _mk_cq(CardAction.OTHER, fake_bot),
        PotCard(action=CardAction.OTHER),
        ca,
        fsm,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
        program_type_setter=AsyncMock(),
        settings=_settings(),
    )
    assert ca.text is not None
    assert "закрой активные" in ca.text or "faol harakatlarni" in ca.text


async def test_other_click_with_track_b_treatment_active_blocks(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    """TREATMENT_ACTIVE is also an active state and must block OTHER click."""
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    card = _mk_card(
        track_a_kind=TrackStateKind.EMPTY,
        track_b_kind=TrackStateKind.TREATMENT_ACTIVE,
        track_c_kind=TrackStateKind.EMPTY,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    # S10: contact_id sourced from session.opened_contact_id, not FSM.
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)

    await handle_pot_card_action(
        _mk_cq(CardAction.OTHER, fake_bot),
        PotCard(action=CardAction.OTHER),
        ca,
        fsm,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
        program_type_setter=AsyncMock(),
        settings=_settings(),
    )
    assert ca.text is not None
    assert "закрой активные" in ca.text or "faol harakatlarni" in ca.text


async def test_other_blocked_when_track_d_active(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    """Track D (DIF rescheduled) active → [🔖] blocked."""
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    card = _mk_card(
        track_a_kind=TrackStateKind.EMPTY,
        track_b_kind=TrackStateKind.EMPTY,
        track_c_kind=TrackStateKind.EMPTY,
        track_d=DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 6, 1)),
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)
    await handle_pot_card_action(
        _mk_cq(CardAction.OTHER, fake_bot),
        PotCard(action=CardAction.OTHER),
        ca,
        fsm,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
        program_type_setter=AsyncMock(),
        settings=_settings(),
    )
    assert ca.text is not None
    assert "закрой активные" in ca.text or "faol harakatlarni" in ca.text


async def test_dif_blocked_when_other_active(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    """Track C active → [💉 ДИФ] blocked."""
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    card = _mk_card(
        track_a_kind=TrackStateKind.EMPTY,
        track_b_kind=TrackStateKind.EMPTY,
        track_c_kind=TrackStateKind.OTHER_ACTIVE,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)
    await handle_pot_card_action(
        _mk_cq(CardAction.DIF, fake_bot),
        PotCard(action=CardAction.DIF),
        ca,
        fsm,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
        program_type_setter=AsyncMock(),
        settings=_settings(),
    )
    assert ca.text is not None
    assert "Другое" in ca.text or "Boshqa" in ca.text
