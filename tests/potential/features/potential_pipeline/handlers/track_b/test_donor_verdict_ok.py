"""Phase S15c2 — [✅ Подходит] DatePicker handler for donor verdict ok.

Tests cover:
1. Entry renders calendar + sets FSM state.
2. Day-select calls record_donor_verdict(verdict='ok', donor_expected_at) +
   re-renders main card.
3. Cancel re-renders sub_donor_verdict (preserves FSM data per handlers.md §33).
"""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from potential.features.potential_pipeline.handlers.track_b.donor_verdict_ok import (
    DonorVerdictOkSG,
    enter_donor_verdict_picker,
    handle_donor_verdict_ok_cancel,
    handle_donor_verdict_ok_save,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


async def _fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    return FSMContext(storage=storage, key=key)


def _callback(contact_id: int = 42) -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.message.message_id = 555
    cb.message.message_thread_id = 0
    return cb


def _card(
    *,
    contact_id: int = 42,
    kind: TrackStateKind = TrackStateKind.WAITING_DONOR_VERDICT,
    analysis_result_event_id: int | None = 3,
) -> MagicMock:
    card = MagicMock()
    card.contact.id = contact_id
    card.track_b = AnalysisTrackState(
        kind=kind,
        substage="donor_2nd_waiting",
        verdict="ok",
        donor_verdict_at=date(2026, 5, 15),
        submitted_at=date(2026, 5, 10),
        analysis_result_event_id=analysis_result_event_id,
    )
    return card


async def test_enter_donor_verdict_picker_sets_fsm_and_edits() -> None:
    cb = _callback()
    state = await _fsm()
    edit_message = AsyncMock()

    await enter_donor_verdict_picker(
        cb,
        state,
        contact_id=42,
        previous_event_id=3,
        edit_message=edit_message,
    )

    assert (await state.get_state()) == DonorVerdictOkSG.waiting_date.state
    data = await state.get_data()
    assert data["contact_id"] == 42
    assert data["previous_event_id"] == 3
    edit_message.assert_awaited_once()


async def test_day_select_records_verdict_and_renders_main_card() -> None:
    state = await _fsm()
    await state.set_state(DonorVerdictOkSG.waiting_date)
    await state.update_data(
        contact_id=42,
        previous_event_id=3,
        entry_msg_id=555,
    )

    recorder = AsyncMock()
    recorder.record_donor_verdict = AsyncMock(return_value=50)
    setter = AsyncMock()
    setter.set_program_type = AsyncMock()
    card_fetcher = AsyncMock()
    card2 = _card()
    card_fetcher.fetch_card = AsyncMock(return_value=card2)
    fire_render = MagicMock()

    chosen_date = date(2026, 5, 22)
    await handle_donor_verdict_ok_save(
        telegram_id=99,
        state=state,
        chosen_date=chosen_date,
        recorder=recorder,
        setter=setter,
        card_fetcher=card_fetcher,
        bot=MagicMock(),
        fire_and_forget_card_render=fire_render,
        settings=MagicMock(call=MagicMock(webapp_url="https://example.com")),
    )

    recorder.record_donor_verdict.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
        previous_event_id=3,
        verdict="ok",
        donor_expected_at=chosen_date,
    )
    fire_render.assert_called_once()
    assert (await state.get_state()) is None


async def test_day_select_sets_program_type_surrogate_donor() -> None:
    state = await _fsm()
    await state.set_state(DonorVerdictOkSG.waiting_date)
    await state.update_data(
        contact_id=42,
        previous_event_id=3,
        entry_msg_id=555,
    )

    recorder = AsyncMock()
    recorder.record_donor_verdict = AsyncMock(return_value=50)
    setter = AsyncMock()
    setter.set_program_type = AsyncMock()
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card())
    fire_render = MagicMock()

    chosen_date = date(2026, 5, 22)
    await handle_donor_verdict_ok_save(
        telegram_id=99,
        state=state,
        chosen_date=chosen_date,
        recorder=recorder,
        setter=setter,
        card_fetcher=card_fetcher,
        bot=MagicMock(),
        fire_and_forget_card_render=fire_render,
        settings=MagicMock(call=MagicMock(webapp_url="https://example.com")),
    )

    setter.set_program_type.assert_awaited_once_with(
        contact_id=42,
        telegram_id=99,
        program_type="surrogate_donor",
    )


async def test_cancel_renders_sub_donor_verdict() -> None:
    cb = _callback()
    state = await _fsm()
    await state.set_state(DonorVerdictOkSG.waiting_date)
    await state.update_data(contact_id=42, entry_msg_id=555, previous_event_id=3)

    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=_card())
    fire_render = MagicMock()

    await handle_donor_verdict_ok_cancel(
        cb,
        state,
        card_fetcher=card_fetcher,
        bot=MagicMock(),
        fire_and_forget_sub_donor_verdict_render=fire_render,
    )

    assert (await state.get_state()) is None
    data = await state.get_data()
    assert data.get("contact_id") == 42
    fire_render.assert_called_once()
