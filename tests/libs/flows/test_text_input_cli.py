"""Tests for libs.flows.text_input_cli — CLI normalization engine."""

from __future__ import annotations

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock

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

    async def test_handle_confirm_blanks_translation_draft_in_place(self) -> None:
        """After translation, the waiting-animation draft is blanked in place.

        The last visible frame ("Настраиваю ответ.") must be overwritten with a
        zero-width frame on the SAME draft_id, so it disappears before the card
        re-renders instead of lingering until the draft's server-side TTL. No
        stray real message is created and cli_msg_ids is left untouched.
        """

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
        pm = AsyncMock()
        pm.send = fake_send

        result = await handle_confirm_callback(cb, state, bot, pm)

        assert result is not None
        # Draft blanked with a zero-width frame on its own draft_id.
        blank_calls = [
            c
            for c in bot.send_message_draft.call_args_list
            if c.kwargs.get("text") == "​" and c.kwargs.get("chat_id") == 42
        ]
        assert len(blank_calls) == 1
        assert blank_calls[0].kwargs.get("draft_id") is not None
        # No stray real message is created for blanking.
        assert bot.send_message.call_args_list == []
        # cli_msg_ids carries only the pre-existing flow messages (no tmp bubble).
        assert result.cli_msg_ids == [1, 2]

    async def test_handle_confirm_suppresses_retry_after_on_draft_blank(self) -> None:
        """TelegramRetryAfter while blanking the draft is suppressed, not fatal."""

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
        bot.send_message_draft.side_effect = TelegramRetryAfter(
            method=MagicMock(), message="retry", retry_after=1
        )
        pm = AsyncMock()
        pm.send = fake_send

        result = await handle_confirm_callback(cb, state, bot, pm)

        assert result is not None
        assert result.cli_msg_ids == [1, 2]


class TestStripConfirmLine:
    def test_strips_russian_confirm(self) -> None:
        from libs.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Текст.\n\n**Подтверждаешь?**") == "Текст."

    def test_strips_uzbek_confirm(self) -> None:
        from libs.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Matn.\n\nTasdiqlaysizmi?") == "Matn."

    def test_strips_merge_confirm(self) -> None:
        from libs.flows.text_input_cli import strip_confirm_line

        out = strip_confirm_line("Лечение.\n\n**Добавил к лечению. Подтверждаешь?**")
        assert out == "Лечение."

    def test_preserves_midtext_question(self) -> None:
        from libs.flows.text_input_cli import strip_confirm_line

        text = "Будет ли продолжать? Пока неясно."
        assert strip_confirm_line(text) == text

    def test_strips_only_trailing_trigger_not_leading(self) -> None:
        # End-anchored: the exact trigger word appearing NOT at the end must be
        # left intact (kills a regex mutant that drops the `$` end-anchor).
        from libs.flows.text_input_cli import strip_confirm_line

        text = "Подтверждаешь? Но это в начале фразы. Реальный текст."
        assert strip_confirm_line(text) == text

    def test_already_clean_unchanged(self) -> None:
        from libs.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Доксициклин 14 дней.") == "Доксициклин 14 дней."


class TestNormalizationTaskStoresPureText:
    async def _run(self, final_text: str) -> tuple[AsyncMock, AsyncMock]:
        from unittest.mock import patch

        import libs.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_state.return_value = "OtherFlowSG:waiting_llm_review"
        bot = AsyncMock()
        sent = MagicMock()
        sent.message_id = 777
        bot.send_message.return_value = sent
        pm = AsyncMock()

        with patch.object(
            mod, "stream_to_draft", new=AsyncMock(return_value=(final_text, None))
        ):
            await mod._normalization_task(
                42,
                bot,
                pm,
                state,
                prompt="p",
                entity_id=100,
                cli_msg_ids=[1, 2],
            )
        return state, bot

    async def test_confirm_suffix_not_stored_but_shown(self) -> None:
        state, bot = await self._run("Доксициклин 14 дней.\n\n**Подтверждаешь?**")

        stored = state.update_data.await_args.kwargs["last_normalized_text"]
        assert stored == "Доксициклин 14 дней."
        shown = bot.send_message.await_args.kwargs["text"]
        assert "Доксициклин 14 дней." in shown
        assert "Подтверждаешь?" in shown

    async def test_overlong_display_split_not_truncated(self) -> None:
        # A >4096-char normalization is delivered IN FULL across several
        # messages (no truncation, no overflow); the stored text stays full.
        long_note = "\n".join("А" * 200 for _ in range(40))  # > 4096
        state, bot = await self._run(long_note)

        stored = state.update_data.await_args.kwargs["last_normalized_text"]
        assert stored == long_note  # stored data is not truncated
        assert bot.send_message.await_count >= 2
        for call in bot.send_message.await_args_list:
            assert len(call.kwargs["text"]) <= 4096

    async def test_clarification_stored_verbatim_no_confirm(self) -> None:
        state, bot = await self._run("❓ Уточните дозировку")

        stored = state.update_data.await_args.kwargs["last_normalized_text"]
        assert stored == "❓ Уточните дозировку"
        shown = bot.send_message.await_args.kwargs["text"]
        assert shown == "❓ Уточните дозировку"

    async def test_review_message_delivered_when_text_has_html_chars(self) -> None:
        # Bug #2: a normalized note containing "<" must still be delivered.
        from unittest.mock import patch

        from aiogram.exceptions import TelegramBadRequest

        import libs.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_state.return_value = "OtherFlowSG:waiting_llm_review"
        bot = AsyncMock()
        ok = MagicMock()
        ok.message_id = 777
        bot.send_message.side_effect = [
            TelegramBadRequest(method=MagicMock(), message="can't parse entities"),
            ok,
        ]
        pm = AsyncMock()

        with patch.object(
            mod, "stream_to_draft", new=AsyncMock(return_value=("ИМТ < 18.", None))
        ):
            await mod._normalization_task(
                42,
                bot,
                pm,
                state,
                prompt="p",
                entity_id=100,
                cli_msg_ids=[1],
            )

        assert bot.send_message.await_count == 2
        assert bot.send_message.await_args_list[1].kwargs["parse_mode"] is None
