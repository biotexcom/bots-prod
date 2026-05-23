"""Handler-level tests for tab_switch_callback (Phase S5c)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from aiogram.utils.callback_answer import CallbackAnswer

from call_bot.features.trainee.handlers.tab_switch_callback import (
    handle_tab_switch,
)
from call_bot.services.tab_render_coordinator import (
    SwitchResult,
    TabRenderCoordinator,
)
from libs.templates.main_keyboard import TabSwitch


def _make_callback_answer() -> CallbackAnswer:
    return CallbackAnswer(answered=False)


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
    )

    assert answer.text == "Сначала вернитесь на список"


async def test_router_registers_one_handler() -> None:
    """Smoke test: the factory function returns a router with the callback handler."""
    from call_bot.features.trainee.handlers.tab_switch_callback import (
        create_tab_switch_callback_router,
    )

    router = create_tab_switch_callback_router()
    assert len(router.callback_query.handlers) == 1
    assert router.name == "trainee_tab_switch_callback"
