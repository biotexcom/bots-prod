"""Tests for libs.flows.text_input_cli — CLI normalization engine."""

from __future__ import annotations

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock, patch

from aiogram.exceptions import TelegramRetryAfter

from libs.flows.text_input_cli import (
    CliSaveContext,
    handle_confirm_callback,
    handle_edit_callback,
)
from libs.services.claude_process_manager import StreamEvent


class TestHandleEditCallback:
    async def test_removes_buttons_and_sets_waiting_input(self) -> None:
        cb = AsyncMock()
        cb.message = AsyncMock()
        state = AsyncMock()
        state.get_state.return_value = "SomeSG:waiting_llm_review"
        await handle_edit_callback(cb, state)
        cb.message.edit_reply_markup.assert_awaited_once_with(reply_markup=None)
        state.set_state.assert_awaited_once_with("SomeSG:waiting_input")


class TestHandleConfirmCallback:
    async def test_translates_and_returns_context(self) -> None:
        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="text", text="Uzbek translation")
            yield StreamEvent(kind="end", text="Uzbek translation")

        cb = AsyncMock()
        cb.from_user = MagicMock()
        cb.from_user.id = 42
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Доксициклин 14 дней.",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        bot = AsyncMock()
        pm = AsyncMock()
        pm.send = fake_send

        result = await handle_confirm_callback(cb, state, bot, pm)

        assert result is not None
        assert isinstance(result, CliSaveContext)
        assert result.full_ru == "Доксициклин 14 дней."
        assert result.full_uz == "Uzbek translation"
        assert result.entity_id == 100
        assert result.entry_msg_id == 50

    async def test_translation_error_shows_error_message(self) -> None:
        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="error", text="timeout")

        cb = AsyncMock()
        cb.from_user = MagicMock()
        cb.from_user.id = 42
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Text",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        bot = AsyncMock()
        err_msg = MagicMock()
        err_msg.message_id = 999
        bot.send_message.return_value = err_msg
        pm = AsyncMock()
        pm.send = fake_send

        result = await handle_confirm_callback(cb, state, bot, pm)

        assert result is None
        error_calls = [
            c for c in bot.send_message.call_args_list if c.kwargs.get("text") != "​"
        ]
        assert len(error_calls) == 1
        state.update_data.assert_awaited_once_with(cli_msg_ids=[999])

    async def test_handle_confirm_clears_draft_via_send_message(self) -> None:
        """After translation, draft is cleared by sending a real message."""

        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="text", text="Uzbek translation")
            yield StreamEvent(kind="end", text="Uzbek translation")

        cb = AsyncMock()
        cb.from_user = MagicMock()
        cb.from_user.id = 42
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Текст",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        bot = AsyncMock()
        tmp_msg = MagicMock()
        tmp_msg.message_id = 777
        bot.send_message.return_value = tmp_msg
        pm = AsyncMock()
        pm.send = fake_send

        result = await handle_confirm_callback(cb, state, bot, pm)

        assert result is not None
        bot.send_message.assert_any_call(chat_id=42, text="​")
        assert 777 in result.cli_msg_ids

    async def test_handle_confirm_retries_draft_clear_on_retry_after(self) -> None:
        """TelegramRetryAfter in draft clear → sleep + retry once."""

        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="end", text="Uzbek translation")

        cb = AsyncMock()
        cb.from_user = MagicMock()
        cb.from_user.id = 42
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Текст",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        bot = AsyncMock()
        tmp_msg = MagicMock()
        tmp_msg.message_id = 888
        bot.send_message.side_effect = [
            TelegramRetryAfter(
                method=MagicMock(), message="retry", retry_after=1
            ),
            tmp_msg,
        ]
        pm = AsyncMock()
        pm.send = fake_send

        with patch(
            "libs.flows.text_input_cli.asyncio.sleep",
            new_callable=AsyncMock,
        ) as mock_sleep:
            result = await handle_confirm_callback(cb, state, bot, pm)

        assert result is not None
        mock_sleep.assert_awaited_once_with(1)
        assert bot.send_message.call_count >= 2
        assert 888 in result.cli_msg_ids
