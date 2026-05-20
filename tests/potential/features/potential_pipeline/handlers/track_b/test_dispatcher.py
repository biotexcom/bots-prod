"""handle_analyses_entry routes by track_b.kind + submitted_at (parametrized)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.callback_answer import CallbackAnswer

from call_bot.models.contact import Contact
from call_bot.models.enums import City
from potential.features.potential_pipeline.handlers.track_b.dispatcher import (
    handle_analyses_entry,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


def _settings() -> MagicMock:
    s = MagicMock()
    s.call.webapp_url = "https://example.test"
    return s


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
        city=City.TASHKENT,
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
    card.phones = [MagicMock()]
    return card


_FF = "potential.features.potential_pipeline.handlers.track_b.dispatcher"


@pytest.mark.parametrize(
    ("kind", "submitted_at", "target"),
    [
        (TrackStateKind.EMPTY, None, "enter_picker"),
        (TrackStateKind.CLOSED_SUCCESS, None, "enter_picker"),
        (TrackStateKind.CLOSED_NEGATIVE, None, "enter_picker"),
        (TrackStateKind.ANALYSIS_ACTIVE, None, "ff_waiting"),
        (TrackStateKind.ANALYSIS_ACTIVE, date(2026, 4, 18), "ff_result"),
        (TrackStateKind.TREATMENT_ACTIVE, None, "ff_treatment"),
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

    contact = _contact(age=35, program_type="surrogate")
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_b, contact))

    enter_picker = AsyncMock()
    enter_program_choice = AsyncMock()
    program_type_setter = AsyncMock()
    program_type_setter.set_program_type = AsyncMock(return_value=True)
    callback_answer = CallbackAnswer(answered=False)

    with (
        patch(f"{_FF}.fire_and_forget_sub_analyses_waiting_render") as ff_waiting,
        patch(f"{_FF}.fire_and_forget_sub_analyses_result_render") as ff_result,
        patch(f"{_FF}.fire_and_forget_sub_treatment_render") as ff_treatment,
        patch(f"{_FF}.fire_and_forget_sub_donor_verdict_render") as ff_verdict,
    ):
        await handle_analyses_entry(
            cb,
            state,
            contact_id=42,
            callback_answer=callback_answer,
            card_fetcher=card_fetcher,
            enter_analyses_picker=enter_picker,
            enter_program_choice=enter_program_choice,
            program_type_setter=program_type_setter,
            settings=_settings(),
        )

        if target == "enter_picker":
            enter_picker.assert_awaited_once()
            args = enter_picker.await_args
            assert args is not None
            assert args.args[3] is False
        else:
            enter_picker.assert_not_awaited()

        ff_map = {
            "ff_waiting": ff_waiting,
            "ff_result": ff_result,
            "ff_treatment": ff_treatment,
            "ff_verdict": ff_verdict,
        }
        for name, mock in ff_map.items():
            if name == target:
                mock.assert_called_once()
            else:
                mock.assert_not_called()


async def test_dispatch_contact_deleted_race_returns_silently() -> None:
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
    callback_answer = CallbackAnswer(answered=False)

    with (
        patch(f"{_FF}.fire_and_forget_sub_analyses_waiting_render") as ff_waiting,
        patch(f"{_FF}.fire_and_forget_sub_analyses_result_render") as ff_result,
        patch(f"{_FF}.fire_and_forget_sub_treatment_render") as ff_treatment,
        patch(f"{_FF}.fire_and_forget_sub_donor_verdict_render") as ff_verdict,
    ):
        await handle_analyses_entry(
            cb,
            state,
            contact_id=42,
            callback_answer=callback_answer,
            card_fetcher=card_fetcher,
            enter_analyses_picker=enter_picker,
            enter_program_choice=enter_program_choice,
            program_type_setter=program_type_setter,
            settings=_settings(),
        )

        enter_picker.assert_not_awaited()
        enter_program_choice.assert_not_awaited()
        ff_waiting.assert_not_called()
        ff_result.assert_not_called()
        ff_treatment.assert_not_called()
        ff_verdict.assert_not_called()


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
        settings=_settings(),
    )

    enter_picker.assert_not_awaited()
    enter_program_choice.assert_not_awaited()
    assert callback_answer.text


@pytest.mark.parametrize(
    ("age", "expects_choice"),
    [
        (18, True),
        (31, True),
        (32, False),
        (45, False),
    ],
)
async def test_age_branch_at_donor_boundary(
    age: int,
    expects_choice: bool,
) -> None:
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
        settings=_settings(),
    )

    if expects_choice:
        enter_program_choice.assert_awaited_once()
        args = enter_program_choice.await_args
        assert args is not None
        assert args.args == (cb, state, 42)
        enter_picker.assert_not_awaited()
        setter.set_program_type.assert_not_awaited()
    else:
        enter_program_choice.assert_not_awaited()
        enter_picker.assert_awaited_once()
        setter.set_program_type.assert_awaited_once_with(
            contact_id=42,
            telegram_id=99,
            program_type="surrogate",
        )


async def test_age_le_31_with_program_type_already_set_shows_choice() -> None:
    """S39: always show program choice for age ≤ 31, even with program_type set."""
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
        settings=_settings(),
    )

    enter_program_choice.assert_awaited_once()
    enter_picker.assert_not_awaited()
    setter.set_program_type.assert_not_awaited()


async def test_validation_skipped_for_active_track_state() -> None:
    cb = _callback()
    state = await _fsm()
    contact = _contact(age=None)
    track_b = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
        treatment_event_id=10,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_b, contact))
    callback_answer = CallbackAnswer(answered=False)

    with patch(f"{_FF}.fire_and_forget_sub_treatment_render") as ff_treatment:
        await handle_analyses_entry(
            cb,
            state,
            contact_id=42,
            callback_answer=callback_answer,
            card_fetcher=card_fetcher,
            enter_analyses_picker=AsyncMock(),
            enter_program_choice=AsyncMock(),
            program_type_setter=AsyncMock(),
            settings=_settings(),
        )

        ff_treatment.assert_called_once()
        assert not callback_answer.text
