"""Owner tab-switch guard (MCP1): a stale obzvon/potential tap is rejected."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from aiogram.utils.callback_answer import CallbackAnswer

from apps.call_bot.features.trainee.handlers.tab_switch_callback import (
    handle_tab_switch,
)
from libs.models.enums import ManagerRole
from libs.templates.main_keyboard import TabSwitch


def _callback_answer() -> CallbackAnswer:
    return CallbackAnswer(answered=False)


async def test_owner_obzvon_tap_rejected_no_switch() -> None:
    coordinator = AsyncMock()
    ca = _callback_answer()

    await handle_tab_switch(
        telegram_id=7001,
        callback_data=TabSwitch(to="obzvon"),
        callback_answer=ca,
        coordinator=coordinator,
        state=AsyncMock(),
        bot=MagicMock(),
        role=ManagerRole.OWNER,
    )

    coordinator.switch_tab.assert_not_called()
    assert ca.text is not None  # rejection toast set


async def test_owner_qa_tap_allowed() -> None:
    coordinator = AsyncMock()
    coordinator.switch_tab.return_value = MagicMock(
        popup_text=None, entering_qa=True, leaving_qa=False, cleanup_msg_ids=[]
    )
    await handle_tab_switch(
        telegram_id=7001,
        callback_data=TabSwitch(to="qa"),
        callback_answer=_callback_answer(),
        coordinator=coordinator,
        state=AsyncMock(),
        bot=MagicMock(),
        role=ManagerRole.OWNER,
    )
    coordinator.switch_tab.assert_awaited_once()


async def test_trainee_obzvon_tap_allowed() -> None:
    coordinator = AsyncMock()
    coordinator.switch_tab.return_value = MagicMock(
        popup_text=None, entering_qa=False, leaving_qa=False, cleanup_msg_ids=[]
    )
    await handle_tab_switch(
        telegram_id=7002,
        callback_data=TabSwitch(to="obzvon"),
        callback_answer=_callback_answer(),
        coordinator=coordinator,
        state=AsyncMock(),
        bot=MagicMock(),
    )
    coordinator.switch_tab.assert_awaited_once()
