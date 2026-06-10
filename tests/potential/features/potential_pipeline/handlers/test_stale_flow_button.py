"""Stale `fls:` catch-all — strip + session-expired notice (design §2.1).

Direct handler invocation (handlers.md §28 pattern) — the include-order
drift-lock lives at the bottom of this same file.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramBadRequest
from structlog.testing import capture_logs

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from potential.features.potential_pipeline.handlers.stale_flow_button import (
    on_stale_flow_button,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)


def _make_cb() -> AsyncMock:
    cb = AsyncMock()
    cb.from_user = MagicMock()
    cb.from_user.id = 42
    cb.bot = AsyncMock()
    cb.message = MagicMock()
    cb.message.message_id = 777
    return cb


class TestOnStaleFlowButton:
    @pytest.mark.parametrize("step", [FlowStepAction.CANCEL, FlowStepAction.CONFIRM])
    async def test_strips_markup_and_sends_notice(self, step: FlowStepAction) -> None:
        cb = _make_cb()
        state = AsyncMock()
        state.get_state.return_value = None
        await on_stale_flow_button(cb, state, FlowStepCb(step=step))
        cb.bot.edit_message_reply_markup.assert_awaited_once_with(
            chat_id=42, message_id=777, reply_markup=None
        )
        cb.bot.send_message.assert_awaited_once_with(
            chat_id=42, text=MainCardTemplates.popup_session_expired()
        )

    async def test_logs_business_event(self) -> None:
        cb = _make_cb()
        state = AsyncMock()
        state.get_state.return_value = "DeadSG:waiting_end_date"
        with capture_logs() as logs:
            await on_stale_flow_button(cb, state, FlowStepCb(step=FlowStepAction.CANCEL))
        events = [e for e in logs if e["event"] == "normalizer_stale_flow_button"]
        assert events
        assert events[0]["step"] == "cancel"
        assert events[0]["fsm_state"] == "DeadSG:waiting_end_date"
        assert events[0]["tid"] == 42

    async def test_strip_failure_still_sends_notice(self) -> None:
        # Edge 4: message too old / already edited — the notice is the
        # load-bearing part.
        cb = _make_cb()
        cb.bot.edit_message_reply_markup.side_effect = TelegramBadRequest(
            method=MagicMock(), message="message can't be edited"
        )
        state = AsyncMock()
        state.get_state.return_value = None
        await on_stale_flow_button(cb, state, FlowStepCb(step=FlowStepAction.CANCEL))
        cb.bot.send_message.assert_awaited_once()

    async def test_inaccessible_message_skips_strip_sends_notice(self) -> None:
        cb = _make_cb()
        cb.message = None
        state = AsyncMock()
        state.get_state.return_value = None
        await on_stale_flow_button(cb, state, FlowStepCb(step=FlowStepAction.CONFIRM))
        cb.bot.edit_message_reply_markup.assert_not_awaited()
        cb.bot.send_message.assert_awaited_once()

    async def test_does_not_touch_fsm(self) -> None:
        # Nothing to clean — the flow is already dead; clearing could wipe a
        # DIFFERENT live flow's scratch.
        cb = _make_cb()
        state = AsyncMock()
        state.get_state.return_value = None
        await on_stale_flow_button(cb, state, FlowStepCb(step=FlowStepAction.CANCEL))
        state.set_state.assert_not_awaited()
        state.clear.assert_not_awaited()
        state.update_data.assert_not_awaited()
