"""fix-4 §4.6 behavioural drift-lock: on an AGE_STOP card EVERY action in
AGE_STOP_BLOCKED_ACTIONS pops and enters NO flow (set-equality alone can go
green with a missing guard — grill §5.4)."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.potential.features.potential_pipeline.callbacks import (
    AGE_STOP_BLOCKED_ACTIONS,
    STOP_BLOCKED_ACTIONS,
    CardAction,
    PotCard,
)
from apps.potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_action,
    handle_transfer_screen,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from apps.potential.models.track_state import CokeState, OtherTrackState, PeriodState
from libs.models.contact import Contact


def _card() -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=42,
            name="Марьям",
            age=42,
            date_of_birth=None,
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        analyses=AnalysesState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.AGE_STOP,
    )


def _callback(action: CardAction) -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 777
    cb.message.message_id = 5
    cb.answer = AsyncMock()
    cb.bot = MagicMock()
    return cb


@pytest.mark.parametrize(
    "action",
    sorted(AGE_STOP_BLOCKED_ACTIONS - {CardAction.TRANSFER}, key=str),
)
async def test_age_stop_action_pops_and_enters_no_flow(action: CardAction) -> None:
    card = _card()
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 42}
    fetcher = AsyncMock()
    fetcher.fetch_card.return_value = card
    state = AsyncMock()
    callback_answer = MagicMock()
    await handle_pot_card_action(
        _callback(action),
        PotCard(action=action),
        callback_answer,
        state,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=fetcher,
    )
    assert callback_answer.text == MainCardTemplates.popup_door_age_surrogate()
    state.set_state.assert_not_awaited()  # no flow entered


def _stopped_card(reason: str = "Гидросальпинкс") -> PotentialCardData:
    """fix-5 F2-65: a FULL STOP — doctor-1 rejected, no donor try. Not AGE_STOP:
    this door is gate-derived (`compute_conduit_gates`), not mode-derived."""
    return PotentialCardData(
        contact=Contact(
            id=42,
            name="Марьям",
            age=30,
            date_of_birth=None,
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        analyses=AnalysesState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            verdict="rejected",
            full_ru=reason,
        ),
    )


@pytest.mark.parametrize(
    "action",
    sorted(STOP_BLOCKED_ACTIONS - {CardAction.TRANSFER}, key=str),
)
async def test_full_stop_action_pops_the_doctors_own_words(action: CardAction) -> None:
    """F2-65 §1: the press does nothing but explain itself, in the doctor's words."""
    card = _stopped_card()
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 42}
    fetcher = AsyncMock()
    fetcher.fetch_card.return_value = card
    state = AsyncMock()
    callback_answer = MagicMock()
    await handle_pot_card_action(
        _callback(action),
        PotCard(action=action),
        callback_answer,
        state,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=fetcher,
    )
    assert callback_answer.text == MainCardTemplates.popup_door_doctor_refused(
        "Гидросальпинкс"
    )
    state.set_state.assert_not_awaited()  # no flow entered


async def test_full_stop_without_doctor_words_uses_the_plain_door_text() -> None:
    """No motivation recorded → the owner-authored «работа завершена», never an
    empty «Врач отказал: » tail (owner ruling 2026-07-27)."""
    card = _stopped_card(reason="")
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 42}
    fetcher = AsyncMock()
    fetcher.fetch_card.return_value = card
    callback_answer = MagicMock()
    await handle_pot_card_action(
        _callback(CardAction.DIF),
        PotCard(action=CardAction.DIF),
        callback_answer,
        AsyncMock(),
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=fetcher,
    )
    assert callback_answer.text == MainCardTemplates.popup_door_full_stop()


async def test_full_stop_transfer_pops_and_shows_no_screen() -> None:
    """Post-work (reviewer fan-out, triple-confirmed): TRANSFER is a
    STOP_BLOCKED_ACTIONS member, but `handle_transfer_screen` checked only
    AGE_STOP — a doctor-rejected girl's red Передать opened the real transfer
    screen. The full-stop parametrized loop above excludes TRANSFER (own
    handler), and unlike the AGE_STOP door its dedicated test was never
    written — so the gap survived every suite run."""
    card = _stopped_card()
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 42}
    fetcher = AsyncMock()
    fetcher.fetch_card.return_value = card
    cb = _callback(CardAction.TRANSFER)
    with patch(
        "apps.potential.features.potential_pipeline.handlers.transfer_flow"
        ".show_transfer_screen",
        new=AsyncMock(),
    ) as screen:
        await handle_transfer_screen(
            cb, session=session, card_fetcher=fetcher, manager_repo=AsyncMock()
        )
    cb.answer.assert_awaited_once_with(
        MainCardTemplates.popup_door_doctor_refused("Гидросальпинкс"),
        show_alert=False,
    )
    screen.assert_not_awaited()


async def test_age_stop_transfer_pops_and_shows_no_screen() -> None:
    card = _card()
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 42}
    fetcher = AsyncMock()
    fetcher.fetch_card.return_value = card
    cb = _callback(CardAction.TRANSFER)
    with patch(
        "apps.potential.features.potential_pipeline.handlers.transfer_flow"
        ".show_transfer_screen",
        new=AsyncMock(),
    ) as screen:
        await handle_transfer_screen(
            cb, session=session, card_fetcher=fetcher, manager_repo=AsyncMock()
        )
    # fix-5 (owner 2026-07-27): a blocked button gets a self-dismissing TOAST,
    # never a modal alert — middleware.md §5 / norm 4. Used to assert show_alert=True.
    cb.answer.assert_awaited_once_with(
        MainCardTemplates.popup_door_age_surrogate(), show_alert=False
    )
    screen.assert_not_awaited()
