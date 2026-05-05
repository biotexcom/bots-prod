"""handle_analyses_entry routes by track_b.kind + submitted_at (parametrized)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.callback_answer import CallbackAnswer

from call_bot.models.contact import Contact
from potential.features.potential_pipeline.handlers.track_b.dispatcher import (
    handle_analyses_entry,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


async def _fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    return FSMContext(storage=storage, key=key)


def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.message.message_id = 555
    cb.message.message_thread_id = 0
    return cb


def _contact(
    *,
    age: int | None = 28,
    height: int | None = 170,
    weight: int | None = 60,
    children_count: int | None = 1,
    cesarean_count: int | None = 0,
    program_type: str | None = None,
) -> Contact:
    return Contact(
        id=42,
        name="Маша",
        age=age,
        height=height,
        weight=weight,
        children_count=children_count,
        cesarean_count=cesarean_count,
        program_type=program_type,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


def _card(
    track_b: AnalysisTrackState,
    contact: Contact | None = None,
) -> MagicMock:
    card = MagicMock()
    card.contact = contact if contact is not None else _contact()
    card.track_b = track_b
    return card


@pytest.mark.parametrize(
    ("kind", "submitted_at", "target"),
    [
        (TrackStateKind.EMPTY, None, "enter_picker"),
        (TrackStateKind.CLOSED_SUCCESS, None, "enter_picker"),
        (TrackStateKind.CLOSED_NEGATIVE, None, "enter_picker"),
        (TrackStateKind.ANALYSIS_ACTIVE, None, "render_waiting"),
        (TrackStateKind.ANALYSIS_ACTIVE, date(2026, 4, 18), "render_result"),
        (TrackStateKind.TREATMENT_ACTIVE, None, "render_treatment"),
    ],
)
async def test_dispatch_by_track_b_kind_and_submit_state(
    kind: TrackStateKind,
    submitted_at: date | None,
    target: str,
) -> None:
    cb = _callback()
    state = await _fsm()

    if kind == TrackStateKind.ANALYSIS_ACTIVE:
        track_b = AnalysisTrackState(
            kind=kind,
            appointment_date=date(2026, 4, 22),
            appointment_event_id=7,
            submitted_at=submitted_at,
        )
    elif kind == TrackStateKind.TREATMENT_ACTIVE:
        track_b = AnalysisTrackState(
            kind=kind,
            treatment_end_date=date(2026, 5, 2),
            treatment_event_id=10,
        )
    else:
        track_b = AnalysisTrackState(kind=kind)

    # S15b: pre-picker kinds need program_type already set to bypass choice.
    contact = _contact(program_type="surrogate")
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_b, contact))

    enter_picker = AsyncMock()
    enter_program_choice = AsyncMock()
    program_type_setter = AsyncMock()
    program_type_setter.set_program_type = AsyncMock(return_value=True)
    render_waiting = AsyncMock()
    render_result = AsyncMock()
    render_treatment = AsyncMock()
    callback_answer = CallbackAnswer(answered=False)

    await handle_analyses_entry(
        cb,
        state,
        contact_id=42,
        callback_answer=callback_answer,
        card_fetcher=card_fetcher,
        enter_analyses_picker=enter_picker,
        enter_program_choice=enter_program_choice,
        program_type_setter=program_type_setter,
        render_sub_analyses_waiting=render_waiting,
        render_sub_analyses_result=render_result,
        render_sub_treatment=render_treatment,
    )

    if target == "enter_picker":
        enter_picker.assert_awaited_once()
        # is_retake should be False for entry from main card
        args = enter_picker.await_args
        assert args is not None
        assert args.args[3] is False
    else:
        enter_picker.assert_not_awaited()

    if target == "render_waiting":
        render_waiting.assert_awaited_once()
    else:
        render_waiting.assert_not_awaited()

    if target == "render_result":
        render_result.assert_awaited_once()
    else:
        render_result.assert_not_awaited()

    if target == "render_treatment":
        render_treatment.assert_awaited_once()
    else:
        render_treatment.assert_not_awaited()


async def test_dispatch_contact_deleted_race_returns_silently() -> None:
    """TG-1: ContactNotFoundError inside TaskGroup -> safe_fetch_card returns
    None -> dispatcher logs + returns without invoking any render branch.
    """
    from call_bot.errors import ContactNotFoundError

    cb = _callback()
    state = await _fsm()

    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(
        side_effect=ExceptionGroup("tg", [ContactNotFoundError(contact_id=42)]),
    )
    enter_picker = AsyncMock()
    enter_program_choice = AsyncMock()
    program_type_setter = AsyncMock()
    render_waiting = AsyncMock()
    render_result = AsyncMock()
    render_treatment = AsyncMock()
    callback_answer = CallbackAnswer(answered=False)

    await handle_analyses_entry(
        cb,
        state,
        contact_id=42,
        callback_answer=callback_answer,
        card_fetcher=card_fetcher,
        enter_analyses_picker=enter_picker,
        enter_program_choice=enter_program_choice,
        program_type_setter=program_type_setter,
        render_sub_analyses_waiting=render_waiting,
        render_sub_analyses_result=render_result,
        render_sub_treatment=render_treatment,
    )

    enter_picker.assert_not_awaited()
    enter_program_choice.assert_not_awaited()
    render_waiting.assert_not_awaited()
    render_result.assert_not_awaited()
    render_treatment.assert_not_awaited()


# -----------------------------------------------------------------------------
# Phase S15b — pre-analyses gate (validation + age branching)
# -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "missing_field",
    ["age", "height", "weight", "children_count", "cesarean_count"],
)
async def test_validation_popup_for_missing_field(missing_field: str) -> None:
    cb = _callback()
    state = await _fsm()
    contact = _contact(**{missing_field: None})
    track_b = AnalysisTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_b, contact))
    enter_picker = AsyncMock()
    enter_program_choice = AsyncMock()
    setter = AsyncMock()
    callback_answer = CallbackAnswer(answered=False)

    await handle_analyses_entry(
        cb,
        state,
        contact_id=42,
        callback_answer=callback_answer,
        card_fetcher=card_fetcher,
        enter_analyses_picker=enter_picker,
        enter_program_choice=enter_program_choice,
        program_type_setter=setter,
    )

    enter_picker.assert_not_awaited()
    enter_program_choice.assert_not_awaited()
    assert callback_answer.text  # validation popup set


@pytest.mark.parametrize(
    ("age", "expects_choice"),
    [
        (18, True),    # well under boundary
        (31, True),    # boundary inclusive (donor-eligible)
        (32, False),   # boundary exclusive (auto-surrogate)
        (45, False),   # well over boundary
    ],
)
async def test_age_branch_at_donor_boundary(
    age: int, expects_choice: bool,
) -> None:
    """Age boundary 31 inclusive — drives the choice/auto-surrogate split.
    Mutation-coverage: catches `<=` → `<` mutations on _DONOR_AGE_MAX_INCLUSIVE.
    """
    cb = _callback()
    state = await _fsm()
    contact = _contact(age=age, program_type=None)
    track_b = AnalysisTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_b, contact))
    enter_picker = AsyncMock()
    enter_program_choice = AsyncMock()
    setter = AsyncMock()
    setter.set_program_type = AsyncMock(return_value=True)
    callback_answer = CallbackAnswer(answered=False)

    await handle_analyses_entry(
        cb,
        state,
        contact_id=42,
        callback_answer=callback_answer,
        card_fetcher=card_fetcher,
        enter_analyses_picker=enter_picker,
        enter_program_choice=enter_program_choice,
        program_type_setter=setter,
    )

    if expects_choice:
        enter_program_choice.assert_awaited_once_with(cb, state, 42)
        enter_picker.assert_not_awaited()
        setter.set_program_type.assert_not_awaited()
    else:
        enter_program_choice.assert_not_awaited()
        enter_picker.assert_awaited_once()
        setter.set_program_type.assert_awaited_once_with(
            contact_id=42, telegram_id=99, program_type="surrogate",
        )


async def test_age_le_31_with_program_type_already_set_skips_choice() -> None:
    cb = _callback()
    state = await _fsm()
    contact = _contact(age=28, program_type="surrogate")
    track_b = AnalysisTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_b, contact))
    enter_picker = AsyncMock()
    enter_program_choice = AsyncMock()
    setter = AsyncMock()
    callback_answer = CallbackAnswer(answered=False)

    await handle_analyses_entry(
        cb,
        state,
        contact_id=42,
        callback_answer=callback_answer,
        card_fetcher=card_fetcher,
        enter_analyses_picker=enter_picker,
        enter_program_choice=enter_program_choice,
        program_type_setter=setter,
    )

    enter_program_choice.assert_not_awaited()
    enter_picker.assert_awaited_once()
    setter.set_program_type.assert_not_awaited()


async def test_validation_skipped_for_active_track_state() -> None:
    """Existing ANALYSIS_ACTIVE/TREATMENT_ACTIVE flows must not re-validate
    (per design §1.2 — anketa validated only on the FIRST tap).
    """
    cb = _callback()
    state = await _fsm()
    contact = _contact(age=None)  # would normally fail validation
    track_b = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
        treatment_event_id=10,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_b, contact))
    render_treatment = AsyncMock()
    callback_answer = CallbackAnswer(answered=False)

    await handle_analyses_entry(
        cb,
        state,
        contact_id=42,
        callback_answer=callback_answer,
        card_fetcher=card_fetcher,
        enter_analyses_picker=AsyncMock(),
        enter_program_choice=AsyncMock(),
        program_type_setter=AsyncMock(),
        render_sub_treatment=render_treatment,
    )

    render_treatment.assert_awaited_once()
    assert not callback_answer.text  # no popup
