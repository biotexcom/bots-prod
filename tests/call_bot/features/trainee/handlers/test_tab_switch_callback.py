"""Handler-level tests for tab_switch_callback (Phase S5c + S49 QA)."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.callback_answer import CallbackAnswer

from call_bot.features.trainee.handlers.tab_switch_callback import (
    handle_tab_switch,
)
from call_bot.services.tab_render_coordinator import (
    SwitchResult,
    TabRenderCoordinator,
)
from libs.templates.main_keyboard import TabSwitch
from qa.features.qa_assistant.states import QASg


def _make_callback_answer() -> CallbackAnswer:
    return CallbackAnswer(answered=False)


def _make_state() -> FSMContext:
    storage = MemoryStorage()
    return FSMContext(
        storage=storage,
        key=StorageKey(
            bot_id=1, chat_id=42, user_id=42, thread_id=None, destiny="default"
        ),
    )


async def test_already_active_sets_popup_text() -> None:
    coord = AsyncMock(spec=TabRenderCoordinator)
    coord.switch_tab.return_value = SwitchResult(
        already_active=True,
        popup_text="Эта вкладка уже активна",
    )
    answer = _make_callback_answer()

    await handle_tab_switch(
        telegram_id=42,
        callback_data=TabSwitch(to="obzvon"),
        callback_answer=answer,
        coordinator=coord,
        state=_make_state(),
        bot=AsyncMock(),
    )

    assert answer.text == "Эта вкладка уже активна"
    coord.switch_tab.assert_awaited_once_with(42, target="obzvon")


async def test_inactive_tap_calls_switch_no_popup() -> None:
    coord = AsyncMock(spec=TabRenderCoordinator)
    coord.switch_tab.return_value = SwitchResult(
        already_active=False,
        popup_text=None,
    )
    answer = _make_callback_answer()

    await handle_tab_switch(
        telegram_id=42,
        callback_data=TabSwitch(to="potential"),
        callback_answer=answer,
        coordinator=coord,
        state=_make_state(),
        bot=AsyncMock(),
    )

    assert answer.text is None
    coord.switch_tab.assert_awaited_once_with(42, target="potential")


async def test_coordinator_exception_propagates() -> None:
    """Bug-class errors propagate → middleware logs → telegram error topic."""
    coord = AsyncMock(spec=TabRenderCoordinator)
    coord.switch_tab.side_effect = RuntimeError("boom")
    answer = _make_callback_answer()

    with pytest.raises(RuntimeError, match="boom"):
        await handle_tab_switch(
            telegram_id=42,
            callback_data=TabSwitch(to="potential"),
            callback_answer=answer,
            coordinator=coord,
            state=_make_state(),
            bot=AsyncMock(),
        )


async def test_blocked_from_card_context_shows_popup() -> None:
    """S48 Fix 6: switching to obzvon while on a potential card → popup."""
    coord = AsyncMock(spec=TabRenderCoordinator)
    coord.switch_tab.return_value = SwitchResult(
        already_active=False,
        popup_text="Сначала вернитесь на список",
    )
    answer = _make_callback_answer()

    await handle_tab_switch(
        telegram_id=42,
        callback_data=TabSwitch(to="obzvon"),
        callback_answer=answer,
        coordinator=coord,
        state=_make_state(),
        bot=AsyncMock(),
    )

    assert answer.text == "Сначала вернитесь на список"


# ---------- QA FSM integration (Phase S49) ----------


async def test_entering_qa_sets_fsm_state() -> None:
    coord = AsyncMock(spec=TabRenderCoordinator)
    coord.switch_tab.return_value = SwitchResult(
        already_active=False,
        popup_text=None,
        entering_qa=True,
    )
    state = _make_state()

    await handle_tab_switch(
        telegram_id=42,
        callback_data=TabSwitch(to="qa"),
        callback_answer=_make_callback_answer(),
        coordinator=coord,
        state=state,
        bot=AsyncMock(),
    )

    current = await state.get_state()
    assert current == QASg.waiting_question.state


async def test_leaving_qa_clears_fsm_and_deletes_msgs() -> None:
    coord = AsyncMock(spec=TabRenderCoordinator)
    coord.switch_tab.return_value = SwitchResult(
        already_active=False,
        popup_text=None,
        leaving_qa=True,
        cleanup_msg_ids=[10, 20, 30],
    )
    state = _make_state()
    await state.set_state(QASg.waiting_question)
    bot = AsyncMock()

    await handle_tab_switch(
        telegram_id=42,
        callback_data=TabSwitch(to="obzvon"),
        callback_answer=_make_callback_answer(),
        coordinator=coord,
        state=state,
        bot=bot,
    )

    current = await state.get_state()
    assert current is None
    await asyncio.sleep(0)
    bot.delete_messages.assert_awaited_once_with(chat_id=42, message_ids=[10, 20, 30])


async def test_leaving_qa_no_msgs_skips_delete() -> None:
    coord = AsyncMock(spec=TabRenderCoordinator)
    coord.switch_tab.return_value = SwitchResult(
        already_active=False,
        popup_text=None,
        leaving_qa=True,
        cleanup_msg_ids=[],
    )
    state = _make_state()
    bot = AsyncMock()

    await handle_tab_switch(
        telegram_id=42,
        callback_data=TabSwitch(to="obzvon"),
        callback_answer=_make_callback_answer(),
        coordinator=coord,
        state=state,
        bot=bot,
    )

    bot.delete_messages.assert_not_awaited()


async def test_router_registers_one_handler() -> None:
    """Smoke test: the factory function returns a router with the callback handler."""
    from call_bot.features.trainee.handlers.tab_switch_callback import (
        create_tab_switch_callback_router,
    )

    router = create_tab_switch_callback_router()
    assert len(router.callback_query.handlers) == 1
    assert router.name == "trainee_tab_switch_callback"
