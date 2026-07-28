"""Tests for apps.potential.flows.text_input_cli — CLI normalization engine."""

from __future__ import annotations

from collections.abc import AsyncIterator, MutableMapping
from pathlib import Path
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.exceptions import TelegramBadRequest
from structlog.testing import capture_logs

from apps.potential.flows.normalizer_templates import NormalizerBannerTemplates
from apps.potential.flows.text_input_cli import (
    CliSaveContext,
    NormalizerLockSG,
    handle_confirm_callback,
    handle_edit_callback,
    start_cli_normalization,
)
from libs.core.i18n import _lang_var
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.engine.claude_process_manager import StreamEvent


def _advisor_mock() -> AsyncMock:
    """Advisor whose build_advisor_context returns an empty block (str)."""
    advisor = AsyncMock()
    advisor.build_advisor_context.return_value = ""
    return advisor


def _make_edit_cb() -> AsyncMock:
    cb = AsyncMock()
    cb.from_user = MagicMock()
    cb.from_user.id = 42
    cb.bot = AsyncMock()
    cb.message = MagicMock()
    cb.message.message_id = 777
    return cb


class TestHandleEditCallback:
    async def test_removes_buttons_and_sets_waiting_input(self) -> None:
        cb = _make_edit_cb()
        state = AsyncMock()
        state.get_state.return_value = "SomeSG:waiting_llm_review"
        await handle_edit_callback(cb, state)
        cb.bot.edit_message_reply_markup.assert_awaited_once_with(
            chat_id=42, message_id=777, reply_markup=None
        )
        state.set_state.assert_awaited_once_with("SomeSG:waiting_input")
        # Mutation lock: the session-expired notice belongs ONLY to the stale
        # branch — a live edit click must never show it.
        cb.bot.send_message.assert_not_awaited()

    async def test_stale_state_sends_session_expired_notice(self) -> None:
        # FSM expired (Redis TTL / restart / /start mid-dialog): the strip
        # already happens; without a reply the manager hits a dead end.
        from apps.potential.features.potential_pipeline.templates.main_card import (
            MainCardTemplates,
        )

        cb = _make_edit_cb()
        state = AsyncMock()
        state.get_state.return_value = None
        with capture_logs() as logs:
            await handle_edit_callback(cb, state)
        cb.bot.edit_message_reply_markup.assert_awaited_once_with(
            chat_id=42, message_id=777, reply_markup=None
        )
        cb.bot.send_message.assert_awaited_once_with(
            chat_id=42, text=MainCardTemplates.popup_session_expired()
        )
        state.set_state.assert_not_awaited()
        events = [e for e in logs if e["event"] == "normalizer_stale_flow_button"]
        assert events
        assert events[0]["step"] == "edit"
        assert events[0]["fsm_state"] is None

    async def test_stale_foreign_state_also_notices(self) -> None:
        # A state exists but is not waiting_llm_review — still a dead screen
        # (design edge 9: a LIVE ✏️ exists only while the state IS the
        # matching waiting_llm_review).
        cb = _make_edit_cb()
        state = AsyncMock()
        state.get_state.return_value = "OtherSG:waiting_input"
        await handle_edit_callback(cb, state)
        cb.bot.send_message.assert_awaited_once()
        state.set_state.assert_not_awaited()

    async def test_stale_absent_message_skips_strip_sends_notice(self) -> None:
        # A stale callback can arrive with message=None — the notice (the
        # load-bearing part) must still go out.
        cb = _make_edit_cb()
        cb.message = None
        state = AsyncMock()
        state.get_state.return_value = None
        await handle_edit_callback(cb, state)
        cb.bot.edit_message_reply_markup.assert_not_awaited()
        cb.bot.send_message.assert_awaited_once()

    async def test_stale_inaccessible_message_still_strips_and_notices(self) -> None:
        # An InaccessibleMessage (message too old — exactly stale-button
        # territory) has message_id but NO edit_reply_markup; the bot-level
        # strip must be used or the handler dies before the notice.
        cb = _make_edit_cb()
        cb.message = MagicMock(spec=["message_id"])
        cb.message.message_id = 777
        state = AsyncMock()
        state.get_state.return_value = None
        await handle_edit_callback(cb, state)
        cb.bot.edit_message_reply_markup.assert_awaited_once_with(
            chat_id=42, message_id=777, reply_markup=None
        )
        cb.bot.send_message.assert_awaited_once()

    async def test_stale_strip_failure_still_sends_notice(self) -> None:
        # Strip is best-effort; its failure must never abort the notice.
        cb = _make_edit_cb()
        cb.bot.edit_message_reply_markup.side_effect = TelegramBadRequest(
            method=MagicMock(), message="message can't be edited"
        )
        state = AsyncMock()
        state.get_state.return_value = None
        await handle_edit_callback(cb, state)
        cb.bot.send_message.assert_awaited_once()


class TestHandleConfirmCallback:
    async def test_translates_and_returns_context(self) -> None:
        async def fake_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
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
        async def fake_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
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

    async def test_empty_translation_treated_as_error(self) -> None:
        # C1: an `end` event with empty text (process crash / blank output) must
        # NOT be saved as a blank Uzbek clinical field. It is a #6 crash →
        # error topic, mirroring the normalization branch's
        # `not final_text` guard (design §5 row #6).
        async def fake_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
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
        assert evts[0]["category"] == "unknown"
        assert evts[0]["log_level"] == "error"
        # Process-per-question reaps the translate process in run_once's finally —
        # no deliberate kill issued from the translation-error branch.
        pm.stop_background.assert_not_called()

    @pytest.mark.parametrize("error_text", ["overloaded", "timeout"])
    async def test_translation_error_logs_error(self, error_text: str) -> None:
        # Design §2.5 (claude-sdk-memory): EVERY category → logger.error →
        # error topic; the transient/serious split is deleted.
        async def fake_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="error", text=error_text)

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
        assert evts[0]["log_level"] == "error"

    async def test_handle_confirm_keeps_cli_msg_ids_on_success(self) -> None:
        """After a successful translation the flow returns the save context with
        cli_msg_ids untouched (run_once owns + cleans its own placeholder; no
        stray real message is created for the translate turn)."""

        async def fake_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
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
        from apps.potential.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Текст.\n\n**Подтверждаешь?**") == "Текст."

    def test_strips_uzbek_confirm(self) -> None:
        from apps.potential.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Matn.\n\nTasdiqlaysizmi?") == "Matn."

    def test_strips_merge_confirm(self) -> None:
        from apps.potential.flows.text_input_cli import strip_confirm_line

        out = strip_confirm_line("Лечение.\n\n**Добавил к лечению. Подтверждаешь?**")
        assert out == "Лечение."

    def test_preserves_midtext_question(self) -> None:
        from apps.potential.flows.text_input_cli import strip_confirm_line

        text = "Будет ли продолжать? Пока неясно."
        assert strip_confirm_line(text) == text

    def test_strips_only_trailing_trigger_not_leading(self) -> None:
        # End-anchored: the exact trigger word appearing NOT at the end must be
        # left intact (kills a regex mutant that drops the `$` end-anchor).
        from apps.potential.flows.text_input_cli import strip_confirm_line

        text = "Подтверждаешь? Но это в начале фразы. Реальный текст."
        assert strip_confirm_line(text) == text

    def test_already_clean_unchanged(self) -> None:
        from apps.potential.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Доксициклин 14 дней.") == "Доксициклин 14 дней."


class TestNormalizationTaskStoresPureText:
    async def _run(self, final_text: str) -> tuple[AsyncMock, AsyncMock]:
        from unittest.mock import patch

        import apps.potential.flows.text_input_cli as mod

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

        # fix-6 T5 (F2-37 п.5): the ❓ is this surface's MACHINE protocol —
        # detection and storage keep it, the manager never sees it.
        stored = state.update_data.await_args.kwargs["last_normalized_text"]
        assert stored == "❓ Уточните дозировку"
        shown = bot.send_message.await_args.kwargs["text"]
        assert shown == "Уточните дозировку"
        # fix-5 T6b: the ❓ screen lands in waiting_llm_review, which ACCEPTS
        # typed text — the manager answers the question by writing.
        state.set_state.assert_awaited_once_with("OtherFlowSG:waiting_llm_review")

    async def test_clarification_keyboard_has_cancel_only(self) -> None:
        from libs.templates.flows import FlowPrompts

        _, bot = await self._run("❓ Уточните дозировку")
        markup = bot.send_message.await_args.kwargs["reply_markup"]
        texts = [b.text for row in markup.inline_keyboard for b in row]
        # fix-5 T6b: ✏️ is gone — writing IS the correction here too. Literal
        # probe: the retired label must never resurface under any template name.
        assert "✏️ Исправить" not in texts
        assert FlowPrompts.flow_cancel_label() in texts

    async def test_review_message_delivered_when_text_has_html_chars(self) -> None:
        # Bug #2: a normalized note containing "<" must still be delivered.
        from unittest.mock import patch

        from aiogram.exceptions import TelegramBadRequest

        import apps.potential.flows.text_input_cli as mod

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

        import apps.potential.flows.text_input_cli as mod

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
        with patch("apps.potential.flows.text_input_cli.fire_and_forget_stream"):
            await start_cli_normalization(
                msg, state, bot, pm, event_context="ctx", advisor=_advisor_mock()
            )
        pm.stop.assert_not_awaited()

    async def test_correction_does_not_kill(self) -> None:
        msg = AsyncMock()
        msg.from_user = MagicMock(id=42)
        msg.text = "сделай короче"
        msg.message_id = 11
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "last_normalized_text": "Доксициклин 14 дней.",
            "correction_count": 0,
        }
        state.get_state.return_value = "VerdictTreatmentSG:waiting_input"
        bot = AsyncMock()
        pm = AsyncMock()
        with patch("apps.potential.flows.text_input_cli.fire_and_forget_stream"):
            await start_cli_normalization(
                msg, state, bot, pm, event_context="ctx", advisor=_advisor_mock()
            )
        pm.stop.assert_not_awaited()


class TestNormalizationErrorBranch:
    async def _run_error(
        self, error_text: str
    ) -> tuple[AsyncMock, AsyncMock, list[MutableMapping[str, Any]]]:
        import apps.potential.flows.text_input_cli as mod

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

    @pytest.mark.parametrize("error_text", ["overloaded", "timeout"])
    async def test_every_error_category_logs_error(self, error_text: str) -> None:
        # Design §2.5 (claude-sdk-memory): EVERY category → logger.error →
        # error topic; the transient/serious split is deleted.
        _, _, cap = await self._run_error(error_text)
        evts = [e for e in cap if e["event"] == "normalizer_claude_error"]
        assert len(evts) == 1
        assert evts[0]["log_level"] == "error"

    async def test_subprocess_spawn_failure_shows_banner_with_cancel(self) -> None:
        # Prod incident 2026-06-02: the `claude` cwd was missing → FileNotFoundError
        # from create_subprocess_exec propagated and the manager saw SILENCE (no
        # banner). Now the real run_once catches the OSError → the standard
        # error banner WITH a Cancel button is shown (serious → topic), and the
        # process kill fires. Cancel then behaves like every other flow's cancel.
        import apps.potential.flows.text_input_cli as mod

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
            )

        # run_once sends a transient placeholder first, then the error banner is
        # the LAST send_message — recoverable (#6 unknown, design §2.4): the
        # keyboard carries [✏️ Исправить][◀ Отмена] for retry in place.
        assert bot.send_message.await_count == 2
        markup = bot.send_message.await_args.kwargs["reply_markup"]
        cb_datas = [b.callback_data for row in markup.inline_keyboard for b in row]
        assert FlowStepCb(step=FlowStepAction.CANCEL).pack() in cb_datas
        # fix-5 T6b: no EDIT step on any CLI keyboard any more.
        assert FlowStepCb(step=FlowStepAction.EDIT).pack() not in cb_datas
        # #6 unknown → error topic. Process-per-question already reaped
        # the failed process in run_once's finally — no explicit kill here.
        evts = [e for e in cap if e["event"] == "normalizer_claude_error"]
        assert evts[0]["log_level"] == "error"


class TestConfirmLanguagePlacement:
    """Placement keys on the manager's UI language; last_normalized_text is
    always UI-language (the normalizer now emits in the UI language)."""

    @pytest.mark.asyncio
    async def test_uz_ui_places_note_in_uz_field_translates_to_russian(self) -> None:
        captured: dict[str, str] = {}

        async def fake_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
            captured["prompt"] = prompt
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

        async def fake_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
            captured["prompt"] = prompt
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
        async def fake_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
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
        existing_text: str | None,
        lang: str,
    ) -> str:
        import apps.potential.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_data.return_value = data
        state.get_state.return_value = "VerdictTreatmentSG:waiting_input"
        bot = AsyncMock()
        pm = AsyncMock()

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
                    advisor=_advisor_mock(),
                )
        finally:
            _lang_var.reset(token)
        return cast(str, task.call_args.kwargs["prompt"])

    async def test_first_input_plain_branch_carries_directive(self) -> None:
        prompt = await self._capture_prompt(
            data={"contact_id": 100}, existing_text=None, lang="ru"
        )
        assert prompt.startswith("OUTPUT-LANGUAGE: ru\n")
        assert "INPUT: Доксициклин 14 дней" in prompt  # plain first-input branch

    async def test_treatment_supplement_branch_carries_directive(self) -> None:
        prompt = await self._capture_prompt(
            data={"contact_id": 100},
            existing_text="Доксициклин 100 мг",
            lang="ru",
        )
        assert prompt.startswith("OUTPUT-LANGUAGE: ru\n")
        assert "CURRENT TREATMENT: Доксициклин 100 мг" in prompt

    async def test_correction_branch_carries_directive_and_anchor(self) -> None:
        # A correction carries ONLY the request + the «CURRENT TEXT (edit
        # this)» anchor (D11: the chronology lives in session memory),
        # still wrapped with the directive.
        prompt = await self._capture_prompt(
            data={
                "contact_id": 100,
                "last_normalized_text": "Старый текст",
                "correction_count": 0,
            },
            existing_text=None,
            lang="ru",
        )
        assert prompt.startswith("OUTPUT-LANGUAGE: ru\n")
        assert "CURRENT TEXT (edit this): Старый текст" in prompt
        assert "HISTORY" not in prompt  # no chronology — memory has it

    async def test_directive_follows_uzbek_ui_language(self) -> None:
        # Kills a hardcoded-"ru" mutant: the directive value is current_lang().
        prompt = await self._capture_prompt(
            data={"contact_id": 100}, existing_text=None, lang="uz"
        )
        assert prompt.startswith("OUTPUT-LANGUAGE: uz\n")


class TestAdvisorWiring:
    """Part A (smart-normalizer): the first prompt carries the builder's
    HISTORY/CURRENT STATE block; corrections never call the builder (D11);
    a DB blip degrades to history-less normalization."""

    @staticmethod
    def _msg() -> AsyncMock:
        msg = AsyncMock()
        msg.from_user = MagicMock(id=42)
        msg.text = "заболела, перенесем"
        msg.message_id = 10
        return msg

    async def _capture(
        self,
        *,
        data: dict[str, object],
        advisor: AsyncMock,
        event_context: str = "reschedule analyses",
    ) -> tuple[str, list[MutableMapping[str, Any]]]:
        import apps.potential.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_data.return_value = data
        state.get_state.return_value = "AnalysesRescheduleSG:waiting_input"
        with (
            patch.object(mod, "fire_and_forget_stream"),
            patch.object(mod, "_normalization_task") as task,
            capture_logs() as cap,
        ):
            await start_cli_normalization(
                self._msg(),
                state,
                AsyncMock(),
                AsyncMock(),
                event_context=event_context,
                advisor=advisor,
            )
        return cast(str, task.call_args.kwargs["prompt"]), cap

    async def test_first_prompt_has_action_history_state_input(self) -> None:
        advisor = AsyncMock()
        advisor.build_advisor_context.return_value = "HISTORY:\nh\nCURRENT STATE:\ns"

        prompt, _ = await self._capture(data={"contact_id": 100}, advisor=advisor)

        positions = [
            prompt.index("OUTPUT-LANGUAGE: ru"),
            prompt.index("ACTION: reschedule analyses"),
            prompt.index("HISTORY:\nh"),
            prompt.index("CURRENT STATE:\ns"),
            prompt.index("INPUT: заболела, перенесем"),
        ]
        assert positions == sorted(positions)
        assert "КОНТЕКСТ:" not in prompt
        assert "ВВОД:" not in prompt
        advisor.build_advisor_context.assert_awaited_once_with(
            contact_id=100, telegram_id=42
        )

    async def test_correction_prompt_builder_not_called(self) -> None:
        advisor = AsyncMock()

        prompt, _ = await self._capture(
            data={
                "contact_id": 100,
                "last_normalized_text": "Старый текст",
                "correction_count": 0,
            },
            advisor=advisor,
        )

        assert prompt == (
            "OUTPUT-LANGUAGE: ru\n"
            "MANAGER REQUEST: заболела, перенесем\n"
            "CURRENT TEXT (edit this): Старый текст"
        )
        advisor.build_advisor_context.assert_not_awaited()

    async def test_advisor_db_error_degrades(self) -> None:
        # PRODUCTION exception shape: fetch_card runs its DB reads in a
        # TaskGroup, so asyncpg errors arrive wrapped in an ExceptionGroup —
        # a plain `except` never matches it (error-handling.md §8).
        import asyncpg

        advisor = AsyncMock()
        advisor.build_advisor_context.side_effect = ExceptionGroup(
            "unhandled errors in a TaskGroup",
            [asyncpg.PostgresError("db down")],
        )

        prompt, cap = await self._capture(data={"contact_id": 100}, advisor=advisor)

        assert "ACTION: reschedule analyses" in prompt
        assert "INPUT: заболела, перенесем" in prompt
        assert "HISTORY" not in prompt
        evts = [e for e in cap if e["event"] == "advisor_context_failed"]
        assert len(evts) == 1

    async def test_advisor_bare_db_error_also_degrades(self) -> None:
        # except* also matches a naked (non-grouped) asyncpg error.
        import asyncpg

        advisor = AsyncMock()
        advisor.build_advisor_context.side_effect = asyncpg.PostgresError("db down")

        prompt, cap = await self._capture(data={"contact_id": 100}, advisor=advisor)

        assert "HISTORY" not in prompt
        assert [e for e in cap if e["event"] == "advisor_context_failed"]

    async def test_advisor_skipped_without_contact_id(self) -> None:
        # FSM data without contact_id → the builder is never called (it would
        # otherwise fetch contact 0); normalization proceeds history-less.
        advisor = AsyncMock()

        prompt, _ = await self._capture(data={}, advisor=advisor)

        assert "ACTION: reschedule analyses" in prompt
        assert "HISTORY" not in prompt
        advisor.build_advisor_context.assert_not_awaited()

    async def test_input_received_logs_full_prompt(self) -> None:
        advisor = AsyncMock()
        advisor.build_advisor_context.return_value = "HISTORY:\nh\nCURRENT STATE:\ns"

        prompt, cap = await self._capture(data={"contact_id": 100}, advisor=advisor)

        evts = [e for e in cap if e["event"] == "normalizer_input_received"]
        assert len(evts) == 1
        assert evts[0]["prompt"] == prompt  # FULL, untruncated (logging.md §2)


class TestTranslationErrorStateRestore:
    async def test_translation_error_restores_pre_confirm_state(self) -> None:
        # C1: waiting_translation has NO cancel handler and a hard content
        # block — the error branch must restore the flow's own state (its
        # waiting_llm_review) so the banner's Cancel button actually works and
        # the manager is not stranded until /start.
        async def fake_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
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
    async def test_confirm_without_contact_id_logs_replies_and_skips_save(
        self,
    ) -> None:
        # FSM wiped mid-flow → contact_id falls back to 0. Without the guard
        # the save crashes later on the contacts FK deep inside the consumer;
        # with it — one loud error-topic event + a session-expired reply
        # (logging.md §5: the manager pressed a button — never dead silence),
        # no translate turn, no save.
        from apps.potential.features.potential_pipeline.templates.main_card import (
            MainCardTemplates,
        )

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
        # The ONLY message is the session-expired reply — no translate placeholder.
        bot.send_message.assert_awaited_once()
        sent_text = bot.send_message.await_args.kwargs["text"]
        assert sent_text == MainCardTemplates.popup_session_expired()
        # The stale card's buttons are NOT stripped before the guard passes.
        cb.message.edit_reply_markup.assert_not_awaited()


class TestBannerKeyboard:
    """fix-5 T6b: EVERY category's banner carries Cancel only — the manager
    retries by WRITING (the review state accepts typed text)."""

    def test_recoverable_banner_keyboard_has_cancel_only(self) -> None:
        from apps.potential.flows.text_input_cli import _banner_keyboard
        from libs.templates.flows import FlowPrompts

        kb = _banner_keyboard("timeout").inline_keyboard
        texts = [b.text for row in kb for b in row]
        # fix-5 T6b: ✏️ is gone — writing IS the correction here too.
        assert "✏️ Исправить" not in texts
        assert FlowPrompts.flow_cancel_label() in texts

    def test_fatal_banner_keyboard_cancel_only(self) -> None:
        from apps.potential.flows.text_input_cli import _banner_keyboard
        from libs.templates.flows import FlowPrompts

        for category in ("credit_limit", "auth"):
            kb = _banner_keyboard(category).inline_keyboard
            texts = [b.text for row in kb for b in row]
            assert texts == [FlowPrompts.flow_cancel_label()]

    def test_unknown_and_unexpected_are_recoverable(self) -> None:
        from apps.potential.flows.text_input_cli import _banner_keyboard

        for category in ("unknown", None, "server_overloaded", "rate_limit"):
            kb = _banner_keyboard(category).inline_keyboard
            texts = [b.text for row in kb for b in row]
            # fix-5 T6b: ✏️ is gone — writing IS the correction here too.
            # (post-work: the assert used to sit OUTSIDE the loop, so only the
            # LAST category was ever checked.)
            assert "✏️ Исправить" not in texts


class TestEntryCatchAll:
    @staticmethod
    def _msg() -> AsyncMock:
        msg = AsyncMock()
        msg.from_user = MagicMock(id=42)
        msg.text = "Доксициклин 14 дней"
        msg.message_id = 10
        return msg

    async def _run(self, data: dict[str, object]) -> AsyncMock:
        import apps.potential.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_data.return_value = data
        state.get_state.return_value = "VerdictTreatmentSG:waiting_input"
        with (
            patch.object(mod, "fire_and_forget_stream"),
            patch.object(mod, "leave_claude_surface", new=AsyncMock()) as leave,
        ):
            await start_cli_normalization(
                self._msg(),
                state,
                AsyncMock(),
                AsyncMock(),
                event_context="ctx",
                advisor=_advisor_mock(),
            )
        return leave

    async def test_entry_catch_all_triggers_on_no_last_normalized(self) -> None:
        # Trigger switched from `if not history:` to `if not last_normalized:`
        # (design §3.1) — a fresh entry cleans slate (incl. SDK memory).
        leave = await self._run({"contact_id": 100})
        leave.assert_awaited_once()

    async def test_correction_entry_does_not_clean(self) -> None:
        leave = await self._run(
            {"contact_id": 100, "last_normalized_text": "Старый текст"}
        )
        leave.assert_not_awaited()


class TestSdkMemoryBoundaries:
    @staticmethod
    def _confirm_state() -> AsyncMock:
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Текст.",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        return state

    @staticmethod
    def _cb() -> AsyncMock:
        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
        return cb

    async def test_translate_turn_runs_memoryless(self) -> None:
        # handle_confirm_callback's translate run_once passes remember=False
        # (design edge 7/12: self-contained one-shot, no transcripts, no resume).
        import apps.potential.flows.text_input_cli as mod

        run = AsyncMock(return_value=("Uzbek", None))
        with patch.object(mod, "run_once", new=run):
            await handle_confirm_callback(
                self._cb(), self._confirm_state(), AsyncMock(), AsyncMock()
            )
        assert run.await_args is not None
        assert run.await_args.kwargs["remember"] is False

    async def test_confirm_clears_memory_after_translation(self) -> None:
        # Design §2.3 confirm boundary: Claude's role ends at ✅ — the session
        # memory (transcript + pointer) is deleted before the save context.
        import apps.potential.flows.text_input_cli as mod

        pm = AsyncMock()
        with patch.object(mod, "run_once", new=AsyncMock(return_value=("Uz", None))):
            result = await handle_confirm_callback(
                self._cb(), self._confirm_state(), AsyncMock(), pm
            )
        assert result is not None
        pm.clear_memory.assert_awaited_once_with(42)

    async def test_failed_translation_does_not_clear_memory(self) -> None:
        # The manager stays in the flow on a translate failure — the memory
        # must survive so a retry keeps everything already agreed.
        import apps.potential.flows.text_input_cli as mod

        pm = AsyncMock()
        bot = AsyncMock()
        bot.send_message.return_value = MagicMock(message_id=999)
        with patch.object(mod, "run_once", new=AsyncMock(return_value=("", "timeout"))):
            result = await handle_confirm_callback(
                self._cb(), self._confirm_state(), bot, pm
            )
        assert result is None
        pm.clear_memory.assert_not_awaited()


class TestConfirmLastResortGuard:
    @staticmethod
    def _confirm_state() -> AsyncMock:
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
        return state

    async def test_unexpected_raise_restores_state_and_shows_banner(self) -> None:
        # Review H1: an unexpected raise inside the translate window (anything
        # run_once does NOT convert into error_text) must not strand the
        # manager in waiting_translation — no cancel handler there, hard
        # content block, dead screen until /start. The last-resort guard logs
        # once, restores the flow state and appends a recoverable banner.
        from libs.flows.text_input_llm import FlowStepAction, FlowStepCb

        async def exploding_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
            raise RuntimeError("unexpected bug")
            yield  # pragma: no cover — async-generator marker

        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
        state = self._confirm_state()
        bot = AsyncMock()
        bot.send_message.return_value = MagicMock(message_id=999)
        pm = AsyncMock()
        pm.send = exploding_send

        with capture_logs() as cap:
            result = await handle_confirm_callback(cb, state, bot, pm)

        assert result is None
        evts = [e for e in cap if e["event"] == "normalizer_confirm_failed"]
        assert len(evts) == 1
        # State restored to the flow's own waiting_llm_review (never stranded).
        set_calls = [c.args[0] for c in state.set_state.await_args_list]
        assert set_calls[-1] == "CokeStopFlowSG:waiting_llm_review"
        # The recoverable banner with [✏️][◀] is the LAST message sent.
        markup = bot.send_message.await_args.kwargs["reply_markup"]
        cb_datas = [b.callback_data for row in markup.inline_keyboard for b in row]
        # fix-5 T6b: no EDIT step on any CLI keyboard any more.
        assert FlowStepCb(step=FlowStepAction.EDIT).pack() not in cb_datas
        assert FlowStepCb(step=FlowStepAction.CANCEL).pack() in cb_datas

    async def test_memory_clear_failure_does_not_fail_confirmed_save(self) -> None:
        # Housekeeping must never fail a CONFIRMED save: clear_memory hitting a
        # Redis blip is logged, the CliSaveContext is still returned (leftover
        # keys expire by TTL / are cleared by the next entry catch-all).
        from redis.exceptions import RedisError

        async def fake_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="end", text="Tarjima")

        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
        state = self._confirm_state()
        bot = AsyncMock()
        bot.send_message.return_value = MagicMock(message_id=999)
        pm = AsyncMock()
        pm.send = fake_send
        pm.clear_memory.side_effect = RedisError("redis down")

        with capture_logs() as cap:
            result = await handle_confirm_callback(cb, state, bot, pm)

        assert result is not None and result.entity_id == 100  # save proceeds
        evts = [
            e for e in cap if e["event"] == "normalizer_confirm_memory_clear_failed"
        ]
        assert len(evts) == 1


class TestTranslateUnknownErrorBanner:
    async def test_unknown_translate_error_shows_surface_fallback(self) -> None:
        # Review (type-design): the translate-error banner must come from
        # banner_or — an unclassified crash shows the normalizer's own
        # «could not process» wording, NOT the generic server banner that
        # classify_error pre-fills for `unknown`.
        async def fake_send(
            tid: int, prompt: str, **_kw: Any
        ) -> AsyncIterator[StreamEvent]:
            yield StreamEvent(kind="error", text="segfault gibberish")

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
        sent_text = bot.send_message.await_args.kwargs["text"]
        assert sent_text == NormalizerBannerTemplates.could_not_process()


class TestWritingIsTheCorrection:
    """fix-5 T6b (owner 2026-07-27): ✏️ Исправить could only be removed because
    the confirm card now ACCEPTS typed text — the two facts must stay together.

    If a future change re-blocks the card, this reds and says why: the manager
    would be left on a screen with ✅ and ◀ and no way to fix his own wording.
    """

    def test_every_confirm_card_state_accepts_text(self) -> None:
        from apps.potential.features.potential_pipeline.handlers import (
            _register_text_states,
        )
        from libs.middleware.dialog.content_filter import ContentFilterMiddleware

        mw = ContentFilterMiddleware(default_msg=lambda: "menu")
        _register_text_states(mw)
        review_rules = [
            (state, rule)
            for state, rule in mw._rules.items()
            if state.endswith(":waiting_llm_review")
        ]
        assert review_rules, "no confirm-card states registered at all"
        for state, rule in review_rules:
            assert "text" in rule.allowed, f"{state} stopped accepting text"

    def test_no_cli_keyboard_offers_edit(self) -> None:
        from apps.potential.flows import text_input_cli

        src = Path(text_input_cli.__file__).read_text(encoding="utf-8")
        assert "FlowStepAction.EDIT" not in src
