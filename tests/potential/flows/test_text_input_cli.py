"""Tests for potential.flows.text_input_cli — CLI normalization engine."""

from __future__ import annotations

from collections.abc import AsyncIterator, MutableMapping
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.exceptions import TelegramBadRequest
from hypothesis import given
from hypothesis import strategies as st
from structlog.testing import capture_logs

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.services.claude_process_manager import StreamEvent
from potential.flows import text_input_cli
from potential.flows.text_input_cli import (
    CliSaveContext,
    NormalizerLockSG,
    handle_confirm_callback,
    handle_edit_callback,
    start_cli_normalization,
)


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
        # The error banner is the send_message carrying a Cancel keyboard (the
        # run_once placeholder send has no reply_markup).
        banner_calls = [
            c
            for c in bot.send_message.call_args_list
            if c.kwargs.get("reply_markup") is not None
        ]
        assert len(banner_calls) == 1
        state.update_data.assert_awaited_once_with(cli_msg_ids=[999])

    @staticmethod
    def _confirm_state() -> AsyncMock:
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Доксициклин 14 дней.",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        return state

    @staticmethod
    def _confirm_cb() -> AsyncMock:
        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
        return cb

    async def test_empty_translation_treated_as_serious_error(self) -> None:
        # C1: an `end` event with empty text (process crash / blank output) must
        # NOT be saved as a blank Uzbek clinical field. It is a #6 crash →
        # serious → error topic, mirroring the normalization branch's
        # `not final_text` guard (design §5 row #6).
        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="end", text="")

        bot = AsyncMock()
        bot.send_message.return_value = MagicMock(message_id=999)
        pm = AsyncMock()
        pm.send = fake_send
        pm.stop_background = MagicMock()

        with capture_logs() as cap:
            result = await handle_confirm_callback(
                self._confirm_cb(), self._confirm_state(), bot, pm
            )

        assert result is None  # NOT saved
        evts = [e for e in cap if e["event"] == "normalizer_translation_error"]
        assert len(evts) == 1
        assert evts[0]["severity"] == "serious"
        assert evts[0]["category"] == "unknown"
        assert evts[0]["log_level"] == "error"
        # Process-per-question reaps the translate process in run_once's finally —
        # no deliberate kill issued from the translation-error branch.
        pm.stop_background.assert_not_called()

    async def test_translation_transient_error_logs_warning(self) -> None:
        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="error", text="overloaded")

        bot = AsyncMock()
        bot.send_message.return_value = MagicMock(message_id=999)
        pm = AsyncMock()
        pm.send = fake_send
        pm.stop_background = MagicMock()

        with capture_logs() as cap:
            await handle_confirm_callback(
                self._confirm_cb(), self._confirm_state(), bot, pm
            )

        evts = [e for e in cap if e["event"] == "normalizer_translation_error"]
        assert evts[0]["severity"] == "transient"
        assert evts[0]["log_level"] == "warning"

    async def test_translation_serious_error_logs_error(self) -> None:
        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="error", text="timeout")

        bot = AsyncMock()
        bot.send_message.return_value = MagicMock(message_id=999)
        pm = AsyncMock()
        pm.send = fake_send
        pm.stop_background = MagicMock()

        with capture_logs() as cap:
            await handle_confirm_callback(
                self._confirm_cb(), self._confirm_state(), bot, pm
            )

        evts = [e for e in cap if e["event"] == "normalizer_translation_error"]
        assert evts[0]["severity"] == "serious"
        assert evts[0]["log_level"] == "error"

    async def test_handle_confirm_keeps_cli_msg_ids_on_success(self) -> None:
        """After a successful translation the flow returns the save context with
        cli_msg_ids untouched (run_once owns + cleans its own placeholder; no
        stray real message is created for the translate turn)."""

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
        pm = AsyncMock()
        pm.send = fake_send

        result = await handle_confirm_callback(cb, state, bot, pm)

        assert result is not None
        # cli_msg_ids carries only the pre-existing flow messages.
        assert result.cli_msg_ids == [1, 2]


class TestStripConfirmLine:
    def test_strips_russian_confirm(self) -> None:
        from potential.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Текст.\n\n**Подтверждаешь?**") == "Текст."

    def test_strips_uzbek_confirm(self) -> None:
        from potential.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Matn.\n\nTasdiqlaysizmi?") == "Matn."

    def test_strips_merge_confirm(self) -> None:
        from potential.flows.text_input_cli import strip_confirm_line

        out = strip_confirm_line("Лечение.\n\n**Добавил к лечению. Подтверждаешь?**")
        assert out == "Лечение."

    def test_preserves_midtext_question(self) -> None:
        from potential.flows.text_input_cli import strip_confirm_line

        text = "Будет ли продолжать? Пока неясно."
        assert strip_confirm_line(text) == text

    def test_strips_only_trailing_trigger_not_leading(self) -> None:
        # End-anchored: the exact trigger word appearing NOT at the end must be
        # left intact (kills a regex mutant that drops the `$` end-anchor).
        from potential.flows.text_input_cli import strip_confirm_line

        text = "Подтверждаешь? Но это в начале фразы. Реальный текст."
        assert strip_confirm_line(text) == text

    def test_already_clean_unchanged(self) -> None:
        from potential.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Доксициклин 14 дней.") == "Доксициклин 14 дней."


class TestNormalizationTaskStoresPureText:
    async def _run(self, final_text: str) -> tuple[AsyncMock, AsyncMock]:
        from unittest.mock import patch

        import potential.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_state.return_value = "OtherFlowSG:waiting_normalizing"
        bot = AsyncMock()
        sent = MagicMock()
        sent.message_id = 777
        bot.send_message.return_value = sent
        pm = AsyncMock()

        with patch.object(
            mod, "run_once", new=AsyncMock(return_value=(final_text, None))
        ):
            await mod._normalization_task(
                42,
                bot,
                pm,
                state,
                prompt="p",
                entity_id=100,
                cli_msg_ids=[1, 2],
                raw_text="ввод",
                history=[],
            )
        return state, bot

    async def test_confirm_suffix_not_stored_but_shown(self) -> None:
        state, bot = await self._run("Доксициклин 14 дней.\n\n**Подтверждаешь?**")

        stored = state.update_data.await_args.kwargs["last_normalized_text"]
        assert stored == "Доксициклин 14 дней."
        shown = bot.send_message.await_args.kwargs["text"]
        assert "Доксициклин 14 дней." in shown
        assert "Подтверждаешь?" in shown
        # Bug 8: a normalized result leaves the busy window for the confirm card.
        state.set_state.assert_awaited_once_with("OtherFlowSG:waiting_llm_review")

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
        # Bug 8: a clarification «❓…» returns to waiting_input (manager answers).
        state.set_state.assert_awaited_once_with("OtherFlowSG:waiting_input")

    async def test_review_message_delivered_when_text_has_html_chars(self) -> None:
        # Bug #2: a normalized note containing "<" must still be delivered.
        from unittest.mock import patch

        from aiogram.exceptions import TelegramBadRequest

        import potential.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_state.return_value = "OtherFlowSG:waiting_normalizing"
        bot = AsyncMock()
        ok = MagicMock()
        ok.message_id = 777
        bot.send_message.side_effect = [
            TelegramBadRequest(method=MagicMock(), message="can't parse entities"),
            ok,
        ]
        pm = AsyncMock()

        with patch.object(
            mod, "run_once", new=AsyncMock(return_value=("ИМТ < 18.", None))
        ):
            await mod._normalization_task(
                42,
                bot,
                pm,
                state,
                prompt="p",
                entity_id=100,
                cli_msg_ids=[1],
                raw_text="ввод",
                history=[],
            )

        assert bot.send_message.await_count == 2
        assert bot.send_message.await_args_list[1].kwargs["parse_mode"] is None

    async def test_send_failure_still_leaves_busy_window(self) -> None:
        # C1: a transient Telegram failure while delivering the confirm card must
        # NOT strand the manager in waiting_normalizing — a hard content block
        # with no buttons («дождитесь ответа модели») they could not escape
        # except via /start. The state leaves the busy window BEFORE the send,
        # so a send failure drops them into the soft waiting_llm_review instead.
        from unittest.mock import patch

        import potential.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_state.return_value = "OtherFlowSG:waiting_normalizing"
        bot = AsyncMock()
        # "chat not found" is re-raised by _send_one (not the parse-fallback case).
        bot.send_message.side_effect = TelegramBadRequest(
            method=MagicMock(), message="chat not found"
        )
        pm = AsyncMock()

        with (
            patch.object(
                mod,
                "run_once",
                new=AsyncMock(return_value=("Доксициклин 14 дней.", None)),
            ),
            pytest.raises(TelegramBadRequest),
        ):
            await mod._normalization_task(
                42,
                bot,
                pm,
                state,
                prompt="p",
                entity_id=100,
                cli_msg_ids=[1],
                raw_text="ввод",
                history=[],
            )

        # Busy window was left before the (failing) send — never stuck in it.
        # The last-resort guard then catches the send failure and retries the
        # transition (the static get_state mock still reports the busy state)
        # before its own banner send fails too → propagates to _on_done.
        assert {c.args[0] for c in state.set_state.await_args_list} == {
            "OtherFlowSG:waiting_llm_review"
        }


class TestNoKillOnEntry:
    # Process-per-question: every send() spawns a fresh process and reaps it in
    # run_once's finally, so start_cli_normalization never issues a deliberate kill
    # — neither on the first input nor on a correction.
    async def test_first_input_does_not_kill(self) -> None:
        msg = AsyncMock()
        msg.from_user = MagicMock(id=42)
        msg.text = "Доксициклин 14 дней"
        msg.message_id = 10
        state = AsyncMock()
        state.get_data.return_value = {"contact_id": 100}  # no last_normalized_text
        state.get_state.return_value = "VerdictTreatmentSG:waiting_input"
        bot = AsyncMock()
        pm = AsyncMock()
        with patch("potential.flows.text_input_cli.fire_and_forget_stream"):
            await start_cli_normalization(msg, state, bot, pm, event_context="ctx")
        pm.stop.assert_not_awaited()

    async def test_correction_does_not_kill(self) -> None:
        msg = AsyncMock()
        msg.from_user = MagicMock(id=42)
        msg.text = "сделай короче"
        msg.message_id = 11
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "normalizer_history": [{"in": "анализы", "out": "Доксициклин 14 дней."}],
            "last_normalized_text": "Доксициклин 14 дней.",
            "correction_count": 0,
        }
        state.get_state.return_value = "VerdictTreatmentSG:waiting_input"
        bot = AsyncMock()
        pm = AsyncMock()
        with patch("potential.flows.text_input_cli.fire_and_forget_stream"):
            await start_cli_normalization(msg, state, bot, pm, event_context="ctx")
        pm.stop.assert_not_awaited()


class TestNormalizationErrorBranch:
    async def _run_error(
        self, error_text: str
    ) -> tuple[AsyncMock, AsyncMock, list[MutableMapping[str, Any]]]:
        import potential.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_state.return_value = "VerdictTreatmentSG:waiting_normalizing"
        bot = AsyncMock()
        err = MagicMock()
        err.message_id = 999
        bot.send_message.return_value = err
        pm = AsyncMock()
        with (
            patch.object(mod, "run_once", new=AsyncMock(return_value=("", error_text))),
            capture_logs() as cap,
        ):
            await mod._normalization_task(
                42,
                bot,
                pm,
                state,
                prompt="p",
                entity_id=100,
                cli_msg_ids=[1, 2],
                raw_text="ввод",
                history=[],
            )
        return state, pm, cap

    async def test_error_appends_banner_keeps_input(self) -> None:
        # Fix :194 — banner id is APPENDED; original input ids survive so Cancel
        # later removes them too.
        state, _pm, _ = await self._run_error("overloaded")
        saved = state.update_data.await_args.kwargs["cli_msg_ids"]
        assert saved == [1, 2, 999]

    async def test_error_leaves_busy_window(self) -> None:
        # Bug 8: the error banner carries a Cancel button, so the flow leaves
        # waiting_normalizing for waiting_llm_review (soft block + CANCEL reachable).
        state, _pm, _ = await self._run_error("overloaded")
        state.set_state.assert_awaited_once_with(
            "VerdictTreatmentSG:waiting_llm_review"
        )

    async def test_error_does_not_explicitly_kill(self) -> None:
        # Process-per-question: run_once's finally reaps the failed process — the
        # error branch no longer issues a deliberate stop_background kill.
        _, pm, _ = await self._run_error("overloaded")
        pm.stop_background.assert_not_called()

    async def test_transient_error_logs_warning_not_error(self) -> None:
        _, _, cap = await self._run_error("overloaded")  # transient
        evts = [e for e in cap if e["event"] == "normalizer_claude_error"]
        assert len(evts) == 1
        assert evts[0]["log_level"] == "warning"
        assert evts[0]["severity"] == "transient"

    async def test_serious_error_logs_error(self) -> None:
        _, _, cap = await self._run_error("timeout")  # serious
        evts = [e for e in cap if e["event"] == "normalizer_claude_error"]
        assert evts[0]["log_level"] == "error"
        assert evts[0]["severity"] == "serious"

    async def test_subprocess_spawn_failure_shows_banner_with_cancel(self) -> None:
        # Prod incident 2026-06-02: the `claude` cwd was missing → FileNotFoundError
        # from create_subprocess_exec propagated and the manager saw SILENCE (no
        # banner). Now the real run_once catches the OSError → the standard
        # error banner WITH a Cancel button is shown (serious → topic), and the
        # process kill fires. Cancel then behaves like every other flow's cancel.
        import potential.flows.text_input_cli as mod

        async def _spawn_fails(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
            raise FileNotFoundError(2, "No such file or directory")
            yield  # pragma: no cover — async-generator marker

        state = AsyncMock()
        state.get_state.return_value = "VerdictTreatmentSG:waiting_normalizing"
        bot = AsyncMock()
        bot.send_message.return_value = MagicMock(message_id=999)
        pm = MagicMock()
        pm.send = _spawn_fails
        pm.stop_background = MagicMock()

        with capture_logs() as cap:
            await mod._normalization_task(
                42,
                bot,
                pm,
                state,
                prompt="p",
                entity_id=100,
                cli_msg_ids=[1, 2],
                raw_text="ввод",
                history=[],
            )

        # run_once sends a transient placeholder first, then the error banner is
        # the LAST send_message — with exactly one Cancel button (FlowStepCb CANCEL).
        assert bot.send_message.await_count == 2
        markup = bot.send_message.await_args.kwargs["reply_markup"]
        button = markup.inline_keyboard[0][0]
        assert button.callback_data == FlowStepCb(step=FlowStepAction.CANCEL).pack()
        # Serious (#6 unknown) → error topic. Process-per-question already reaped
        # the failed process in run_once's finally — no explicit kill here.
        evts = [e for e in cap if e["event"] == "normalizer_claude_error"]
        assert evts[0]["severity"] == "serious"
        assert evts[0]["log_level"] == "error"


class TestConfirmLanguagePlacement:
    """Placement keys on the manager's UI language; last_normalized_text is
    always UI-language (the normalizer now emits in the UI language)."""

    @pytest.mark.asyncio
    async def test_uz_ui_places_note_in_uz_field_translates_to_russian(self) -> None:
        captured: dict[str, str] = {}

        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            captured["prompt"] = prompt
            yield StreamEvent(kind="text", text="Доксициклин 14 дней.")
            yield StreamEvent(kind="end", text="Доксициклин 14 дней.")

        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Doksiklin 14 kun.",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        bot = AsyncMock()
        pm = AsyncMock()
        pm.send = fake_send

        token = _lang_var.set("uz")
        try:
            result = await handle_confirm_callback(cb, state, bot, pm)
        finally:
            _lang_var.reset(token)

        assert result is not None
        assert result.full_uz == "Doksiklin 14 kun."
        assert result.full_ru == "Доксициклин 14 дней."
        assert "TRANSLATE TO RUSSIAN" in captured["prompt"]
        assert "Doksiklin 14 kun." in captured["prompt"]

    @pytest.mark.asyncio
    async def test_ru_ui_places_note_in_ru_field_translates_to_uzbek(self) -> None:
        captured: dict[str, str] = {}

        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            captured["prompt"] = prompt
            yield StreamEvent(kind="text", text="Doksiklin 14 kun.")
            yield StreamEvent(kind="end", text="Doksiklin 14 kun.")

        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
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

        token = _lang_var.set("ru")
        try:
            result = await handle_confirm_callback(cb, state, bot, pm)
        finally:
            _lang_var.reset(token)

        assert result is not None
        assert result.full_ru == "Доксициклин 14 дней."
        assert result.full_uz == "Doksiklin 14 kun."
        assert "TRANSLATE TO UZBEK LATIN" in captured["prompt"]


class TestNoKillOnConfirm:
    async def test_confirm_success_does_not_explicitly_kill(self) -> None:
        # Process-per-question: both the normalization and the translate process
        # are reaped in run_once's finally, so confirm issues no deliberate kill.
        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="end", text="Uzbek")

        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Текст.",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        bot = AsyncMock()
        pm = AsyncMock()
        pm.send = fake_send
        result = await handle_confirm_callback(cb, state, bot, pm)
        assert result is not None
        pm.stop_background.assert_not_called()


class TestOutputLanguageDirective:
    """Every normalize prompt branch must be prefixed with
    `OUTPUT-LANGUAGE: <current_lang()>` so the normalizer emits the note in the
    manager's UI language, not the typed language (design 2026-06-04). One wrap
    covers all four branches; these tests pin each branch + the lang value."""

    @staticmethod
    def _msg() -> AsyncMock:
        msg = AsyncMock()
        msg.from_user = MagicMock(id=42)
        msg.text = "Доксициклин 14 дней"
        msg.message_id = 10
        return msg

    async def _capture_prompt(
        self,
        *,
        data: dict[str, object],
        is_alive: bool,
        existing_text: str | None,
        lang: str,
    ) -> str:
        import potential.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_data.return_value = data
        state.get_state.return_value = "VerdictTreatmentSG:waiting_input"
        bot = AsyncMock()
        pm = AsyncMock()
        # is_alive is a SYNC method in production (not awaited), so it must be a
        # sync mock — an AsyncMock child would return a truthy coroutine and the
        # dead-process branch (`if not is_alive`) could never fire.
        pm.is_alive = MagicMock(return_value=is_alive)

        token = _lang_var.set(lang)
        try:
            with (
                patch.object(mod, "fire_and_forget_stream"),
                patch.object(mod, "_normalization_task") as task,
            ):
                await start_cli_normalization(
                    self._msg(),
                    state,
                    bot,
                    pm,
                    event_context="ctx",
                    existing_text=existing_text,
                )
        finally:
            _lang_var.reset(token)
        return cast(str, task.call_args.kwargs["prompt"])

    async def test_first_input_plain_branch_carries_directive(self) -> None:
        prompt = await self._capture_prompt(
            data={"contact_id": 100}, is_alive=False, existing_text=None, lang="ru"
        )
        assert prompt.startswith("OUTPUT-LANGUAGE: ru\n")
        assert "ВВОД: Доксициклин 14 дней" in prompt  # plain first-input branch

    async def test_treatment_supplement_branch_carries_directive(self) -> None:
        prompt = await self._capture_prompt(
            data={"contact_id": 100},
            is_alive=False,
            existing_text="Доксициклин 100 мг",
            lang="ru",
        )
        assert prompt.startswith("OUTPUT-LANGUAGE: ru\n")
        assert "ДЕЙСТВИЕ: дополнение лечения" in prompt  # supplement branch

    async def test_correction_branch_carries_directive_and_anchor(self) -> None:
        # A correction (non-empty history) rebuilds the full chronology + the
        # «ТЕКУЩИЙ ТЕКСТ (правим его)» anchor, still wrapped with the directive.
        prompt = await self._capture_prompt(
            data={
                "contact_id": 100,
                "normalizer_history": [{"in": "анализы", "out": "Старый текст"}],
                "last_normalized_text": "Старый текст",
                "correction_count": 0,
            },
            is_alive=False,
            existing_text=None,
            lang="ru",
        )
        assert prompt.startswith("OUTPUT-LANGUAGE: ru\n")
        assert "ТЕКУЩИЙ ТЕКСТ (правим его): Старый текст" in prompt
        assert "анализы" in prompt  # chronology carried

    async def test_directive_follows_uzbek_ui_language(self) -> None:
        # Kills a hardcoded-"ru" mutant: the directive value is current_lang().
        prompt = await self._capture_prompt(
            data={"contact_id": 100}, is_alive=False, existing_text=None, lang="uz"
        )
        assert prompt.startswith("OUTPUT-LANGUAGE: uz\n")


class TestTrimHistory:
    """_trim_history: drop oldest WHOLE steps until under both soft caps."""

    def test_under_caps_unchanged(self) -> None:
        history = [{"in": f"i{n}", "out": f"o{n}"} for n in range(3)]
        assert text_input_cli._trim_history(history) == history

    def test_over_step_cap_drops_oldest_keeps_newest(self) -> None:
        history = [{"in": f"i{n}", "out": f"o{n}"} for n in range(12)]
        trimmed = text_input_cli._trim_history(history)
        assert len(trimmed) == text_input_cli._MAX_HISTORY_STEPS
        # OLDEST dropped (pop(0)), newest preserved — kills a pop()→newest mutant.
        assert trimmed[0] == {"in": "i4", "out": "o4"}
        assert trimmed[-1] == {"in": "i11", "out": "o11"}

    def test_over_char_cap_drops_oldest(self) -> None:
        big = "х" * 2000
        history = [{"in": big, "out": big}, {"in": "a", "out": "b"}]
        trimmed = text_input_cli._trim_history(history)
        assert trimmed == [{"in": "a", "out": "b"}]  # 4000 chars > 3500 → oldest out

    def test_single_huge_step_never_dropped(self) -> None:
        # «never below one step»: one over-cap step survives whole.
        huge = [{"in": "х" * 3000, "out": "х" * 3000}]
        assert text_input_cli._trim_history(huge) == huge

    def test_empty_stays_empty(self) -> None:
        assert text_input_cli._trim_history([]) == []

    def test_does_not_mutate_input(self) -> None:
        history = [{"in": f"i{n}", "out": f"o{n}"} for n in range(12)]
        snapshot = list(history)
        text_input_cli._trim_history(history)
        assert history == snapshot

    @given(
        st.lists(
            st.fixed_dictionaries(
                {"in": st.text(max_size=900), "out": st.text(max_size=900)}
            ),
            max_size=15,
        )
    )
    def test_property_suffix_and_caps(self, history: list[dict[str, str]]) -> None:
        trimmed = text_input_cli._trim_history(history)
        # Result is a SUFFIX of the input (only oldest dropped, order kept).
        assert trimmed == history[len(history) - len(trimmed) :]
        if history:
            assert trimmed  # never empties a non-empty history
            assert trimmed[-1] == history[-1]  # newest always kept
        if len(trimmed) > 1:  # caps hold unless the single-step floor applies
            assert len(trimmed) <= text_input_cli._MAX_HISTORY_STEPS
            chars = sum(len(h["in"]) + len(h["out"]) for h in trimmed)
            assert chars <= text_input_cli._MAX_HISTORY_CHARS


class TestTranslationErrorStateRestore:
    async def test_translation_error_restores_pre_confirm_state(self) -> None:
        # C1: waiting_translation has NO cancel handler and a hard content
        # block — the error branch must restore the flow's own state (its
        # waiting_llm_review) so the banner's Cancel button actually works and
        # the manager is not stranded until /start.
        async def fake_send(tid: int, prompt: str) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="error", text="timeout")

        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
        state = AsyncMock()
        state.get_state.return_value = "CokeStopFlowSG:waiting_llm_review"
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Text",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        bot = AsyncMock()
        bot.send_message.return_value = MagicMock(message_id=999)
        pm = AsyncMock()
        pm.send = fake_send

        result = await handle_confirm_callback(cb, state, bot, pm)

        assert result is None
        set_calls = [c.args[0] for c in state.set_state.await_args_list]
        assert set_calls[0] is NormalizerLockSG.waiting_translation
        # ...and the LAST transition restores the flow state captured before.
        assert set_calls[-1] == "CokeStopFlowSG:waiting_llm_review"


class TestConfirmMissingContactGuard:
    async def test_confirm_without_contact_id_logs_and_skips_save(self) -> None:
        # FSM wiped mid-flow → contact_id falls back to 0. Without the guard
        # the save crashes later on the contacts FK deep inside the consumer;
        # with it — one loud error-topic event, no translate turn, no save.
        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
        state = AsyncMock()
        state.get_data.return_value = {"last_normalized_text": "Text"}  # no contact_id
        bot = AsyncMock()
        pm = AsyncMock()

        with capture_logs() as cap:
            result = await handle_confirm_callback(cb, state, bot, pm)

        assert result is None  # not saved
        evts = [e for e in cap if e["event"] == "normalizer_confirm_missing_contact"]
        assert len(evts) == 1
        assert evts[0]["log_level"] == "error"  # reaches the error topic
        state.set_state.assert_not_awaited()  # never entered waiting_translation
        bot.send_message.assert_not_awaited()  # no translate placeholder spawned
