"""handle_analyses_entry routes by track_b.kind + submitted_at (parametrized)."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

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


def _card(track_b: AnalysisTrackState) -> MagicMock:
    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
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
    await state.update_data(contact_id=42)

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

    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card(track_b))

    enter_picker = AsyncMock()
    render_waiting = AsyncMock()
    render_result = AsyncMock()
    render_treatment = AsyncMock()

    await handle_analyses_entry(
        cb,
        state,
        card_fetcher=card_fetcher,
        enter_analyses_picker=enter_picker,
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


async def test_dispatch_no_contact_id_warns_and_returns() -> None:
    cb = _callback()
    state = await _fsm()
    # No contact_id in FSM data.

    card_fetcher = AsyncMock()
    enter_picker = AsyncMock()

    await handle_analyses_entry(
        cb,
        state,
        card_fetcher=card_fetcher,
        enter_analyses_picker=enter_picker,
    )

    card_fetcher.fetch_card.assert_not_called()
    enter_picker.assert_not_called()


async def test_dispatch_contact_deleted_race_returns_silently() -> None:
    """TG-1: ContactNotFoundError inside TaskGroup -> safe_fetch_card returns
    None -> dispatcher logs + returns without invoking any render branch.
    """
    from call_bot.errors import ContactNotFoundError

    cb = _callback()
    state = await _fsm()
    await state.update_data(contact_id=42)

    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(
        side_effect=ExceptionGroup("tg", [ContactNotFoundError(contact_id=42)]),
    )
    enter_picker = AsyncMock()
    render_waiting = AsyncMock()
    render_result = AsyncMock()
    render_treatment = AsyncMock()

    await handle_analyses_entry(
        cb,
        state,
        card_fetcher=card_fetcher,
        enter_analyses_picker=enter_picker,
        render_sub_analyses_waiting=render_waiting,
        render_sub_analyses_result=render_result,
        render_sub_treatment=render_treatment,
    )

    enter_picker.assert_not_awaited()
    render_waiting.assert_not_awaited()
    render_result.assert_not_awaited()
    render_treatment.assert_not_awaited()
