"""Phase S15b — program_choice router + enter_program_choice."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.callback_answer import CallbackAnswer

from potential.features.potential_pipeline.callbacks import (
    ProgramChoice,
    ProgramChoiceAction,
)
from potential.features.potential_pipeline.handlers.track_b.program_choice import (
    ProgramChoiceSG,
    _build_keyboard,
    enter_program_choice,
    handle_program_choice_back,
    handle_program_choice_pick,
)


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


def _settings() -> MagicMock:
    s = MagicMock()
    s.call.webapp_url = "https://example.test"
    return s


async def test_enter_program_choice_sets_state_and_edits_message() -> None:
    from unittest.mock import patch

    cb = _callback()
    state = await _fsm()
    edit_message = AsyncMock()
    card_mock = MagicMock()
    card_mock.contact.age = None
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = card_mock

    with patch(
        "potential.features.potential_pipeline.handlers.track_b.program_choice.build_flow_screen_text",
        return_value="HEADER",
    ):
        await enter_program_choice(
            cb,
            state,
            contact_id=42,
            card_fetcher=card_fetcher,
            edit_message=edit_message,
            settings=_settings(),
        )

    assert (await state.get_state()) == ProgramChoiceSG.picking.state
    data = await state.get_data()
    assert data["contact_id"] == 42
    edit_message.assert_awaited_once()
    assert edit_message.await_args is not None
    kwargs = edit_message.await_args.kwargs
    assert "reply_markup" in kwargs
    kb = kwargs["reply_markup"]
    rows = kb.inline_keyboard
    flat = [btn.callback_data for row in rows for btn in row]
    assert ProgramChoice(action=ProgramChoiceAction.SURROGATE).pack() in flat
    assert ProgramChoice(action=ProgramChoiceAction.SURROGATE_DONOR).pack() in flat
    assert ProgramChoice(action=ProgramChoiceAction.BACK).pack() in flat


@pytest.mark.parametrize(
    ("action", "expected_value"),
    [
        (ProgramChoiceAction.SURROGATE, "surrogate"),
        (ProgramChoiceAction.SURROGATE_DONOR, "surrogate_donor"),
    ],
)
async def test_pick_writes_program_type_and_enters_picker(
    action: ProgramChoiceAction,
    expected_value: str,
) -> None:
    cb = _callback()
    state = await _fsm()
    await state.set_state(ProgramChoiceSG.picking)
    await state.update_data(contact_id=42)

    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=MagicMock())
    enter_picker = AsyncMock()

    card_mock = MagicMock()
    card_mock.contact.age = 25
    card_fetcher.fetch_card.return_value = card_mock

    await handle_program_choice_pick(
        cb,
        ProgramChoice(action=action),
        state,
        card_fetcher=card_fetcher,
        callback_answer=CallbackAnswer(answered=False),
        enter_analyses_picker=enter_picker,
    )

    data = await state.get_data()
    assert data["pending_program_type"] == expected_value
    enter_picker.assert_awaited_once()
    assert enter_picker.await_args is not None
    assert enter_picker.await_args.args[2] == 42  # contact_id positional
    assert enter_picker.await_args.args[3] is False  # is_retake
    assert enter_picker.await_args.kwargs.get("program_type") == expected_value


async def test_pick_idempotent_when_program_type_already_set() -> None:
    """Set-once race: concurrent click after another tab already set the type
    should still continue to the picker without raising — DL-S15-2."""
    cb = _callback()
    state = await _fsm()
    await state.set_state(ProgramChoiceSG.picking)
    await state.update_data(contact_id=42)

    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=MagicMock())
    enter_picker = AsyncMock()

    await handle_program_choice_pick(
        cb,
        ProgramChoice(action=ProgramChoiceAction.SURROGATE),
        state,
        card_fetcher=card_fetcher,
        callback_answer=CallbackAnswer(answered=False),
        enter_analyses_picker=enter_picker,
    )

    enter_picker.assert_awaited_once()


@patch(
    "potential.features.potential_pipeline.handlers.track_b.program_choice"
    ".fire_and_forget_sub_track_b_menu_render",
)
async def test_back_re_renders_submenu_and_clears_fsm(
    mock_render: MagicMock,
) -> None:
    cb = _callback()
    state = await _fsm()
    await state.set_state(ProgramChoiceSG.picking)
    await state.update_data(contact_id=42)

    bot = MagicMock()
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=MagicMock())

    await handle_program_choice_back(
        cb,
        state,
        card_fetcher=card_fetcher,
        bot=bot,
    )

    assert (await state.get_state()) is None
    mock_render.assert_called_once()


# ---------- S49-deploy: donor age blocking ----------


def test_build_keyboard_donor_blocked_shows_danger() -> None:
    kb = _build_keyboard(donor_blocked=True)
    donor_btn = kb.inline_keyboard[0][1]
    assert donor_btn.style == "danger"


def test_build_keyboard_donor_not_blocked_shows_primary() -> None:
    kb = _build_keyboard(donor_blocked=False)
    donor_btn = kb.inline_keyboard[0][1]
    assert donor_btn.style == "primary"


@pytest.mark.parametrize(
    ("age", "should_block"),
    [(31, False), (32, True), (45, True)],
)
async def test_pick_surrogate_donor_age_boundary(
    age: int,
    should_block: bool,
) -> None:
    cb = _callback()
    state = await _fsm()
    await state.set_state(ProgramChoiceSG.picking)
    await state.update_data(contact_id=42)

    card_mock = MagicMock()
    card_mock.contact.age = age
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = card_mock
    enter_picker = AsyncMock()
    answer = CallbackAnswer(answered=False)

    await handle_program_choice_pick(
        cb,
        ProgramChoice(action=ProgramChoiceAction.SURROGATE_DONOR),
        state,
        card_fetcher=card_fetcher,
        callback_answer=answer,
        enter_analyses_picker=enter_picker,
    )

    if should_block:
        assert answer.text is not None
        assert "31" in answer.text
        enter_picker.assert_not_awaited()
    else:
        assert answer.text is None
        enter_picker.assert_awaited_once()


async def test_pick_surrogate_not_blocked_by_age() -> None:
    cb = _callback()
    state = await _fsm()
    await state.set_state(ProgramChoiceSG.picking)
    await state.update_data(contact_id=42)

    card_mock = MagicMock()
    card_mock.contact.age = 45
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = card_mock
    enter_picker = AsyncMock()
    answer = CallbackAnswer(answered=False)

    await handle_program_choice_pick(
        cb,
        ProgramChoice(action=ProgramChoiceAction.SURROGATE),
        state,
        card_fetcher=card_fetcher,
        callback_answer=answer,
        enter_analyses_picker=enter_picker,
    )

    assert answer.text is None
    enter_picker.assert_awaited_once()
