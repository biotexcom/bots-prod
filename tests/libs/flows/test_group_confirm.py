"""F2-53 §3/§4 — the single blue «Подтвердить» and the confirm-with-files
shapes; the keyboard carrier is always the LAST posted message (the
pending_by_msg_id resolve anchors on it)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import structlog.testing

from libs.core.i18n import _lang_var
from libs.flows.group_confirm import (
    group_confirm_keyboard,
    post_group_confirm,
    resolve_confirm_files,
    restore_pending_confirm_keyboards,
    run_turn_with_confirm_lift,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.flows.topic_turns import TurnOutcome

_CHAT, _THREAD = -100500, 7


def test_keyboard_is_one_blue_confirm_button() -> None:
    kb = group_confirm_keyboard()
    assert len(kb.inline_keyboard) == 1 and len(kb.inline_keyboard[0]) == 1
    btn = kb.inline_keyboard[0][0]
    assert btn.text == "Подтвердить"
    assert btn.style == "primary"
    assert FlowStepCb.unpack(btn.callback_data or "").step == FlowStepAction.CONFIRM


def test_keyboard_label_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert group_confirm_keyboard().inline_keyboard[0][0].text == "Tasdiqlash"
    finally:
        _lang_var.reset(token)


def _bot() -> AsyncMock:
    bot = AsyncMock()
    bot.send_message.return_value = SimpleNamespace(message_id=101)
    bot.send_photo.return_value = SimpleNamespace(message_id=102)
    bot.send_media_group.return_value = [
        SimpleNamespace(message_id=103),
        SimpleNamespace(message_id=104),
    ]
    return bot


async def test_text_only_confirm_keyboard_on_message() -> None:
    bot = _bot()
    ids = await post_group_confirm(
        bot,
        None,
        _CHAT,
        _THREAD,
        body_md="Записываю вердикт",
        files=[],
        keyboard=group_confirm_keyboard(),
    )
    assert ids == [101]
    kwargs = bot.send_message.await_args.kwargs
    assert kwargs["reply_markup"] == group_confirm_keyboard()


async def test_single_file_rides_caption_plus_keyboard() -> None:
    # ПРОБА-7: one file + caption + button = one message.
    bot = _bot()
    ids = await post_group_confirm(
        bot,
        None,
        _CHAT,
        _THREAD,
        body_md="Основание — файл.",
        files=[("fid1", "photo")],
        keyboard=group_confirm_keyboard(),
    )
    assert ids == [102]
    kwargs = bot.send_photo.await_args.kwargs
    assert kwargs["caption"] == "Основание — файл."
    assert kwargs["parse_mode"] == "HTML"
    assert kwargs["reply_markup"] == group_confirm_keyboard()


async def test_album_gets_caption_on_last_and_trailing_button_message() -> None:
    # ПРОБЫ 1-4: album(2+)+button is impossible — caption on the LAST item,
    # the button follows as its own message (the keyboard carrier, LAST id).
    bot = _bot()
    ids = await post_group_confirm(
        bot,
        None,
        _CHAT,
        _THREAD,
        body_md="Итог по файлам.",
        files=[("f1", "photo"), ("f2", "photo")],
        keyboard=group_confirm_keyboard(),
    )
    assert ids == [103, 104, 101]  # album ids then the carrier
    media = bot.send_media_group.await_args.kwargs["media"]
    assert media[0].caption is None and media[-1].caption == "Итог по файлам."
    carrier = bot.send_message.await_args.kwargs
    assert carrier["reply_markup"] == group_confirm_keyboard()
    assert "Подтверждаешь?" in carrier["text"]


async def test_restore_puts_the_keyboard_back_on_pending_rows() -> None:
    sender = AsyncMock()
    row = SimpleNamespace(proposal_msg_id=55)
    proposals = AsyncMock()
    proposals.pending_for_topic.return_value = [row]
    n = await restore_pending_confirm_keyboards(
        proposals, sender, _CHAT, _THREAD, log_extra={}
    )
    assert n == 1
    sender.edit_message_reply_markup.assert_awaited_once_with(
        _CHAT, 55, group_confirm_keyboard()
    )


async def test_run_turn_with_confirm_lift_lifts_then_restores_on_posted() -> None:
    # F2-53 §4: lift before the turn, restore after a POSTED turn.
    sender = AsyncMock()
    proposals = AsyncMock()
    proposals.pending_for_topic.return_value = [SimpleNamespace(proposal_msg_id=55)]

    async def _run() -> TurnOutcome:
        return TurnOutcome.POSTED

    outcome = await run_turn_with_confirm_lift(
        proposals, sender, _CHAT, _THREAD, log_extra={}, run=_run
    )
    assert outcome is TurnOutcome.POSTED
    calls = sender.edit_message_reply_markup.await_args_list
    assert calls[0].args == (_CHAT, 55, None)  # lift
    assert calls[-1].args == (_CHAT, 55, group_confirm_keyboard())  # restore


async def test_run_turn_with_confirm_lift_keeps_lifted_on_failed() -> None:
    # Clarify 5: a FAILED turn leaves the buttons lifted for the retry.
    sender = AsyncMock()
    proposals = AsyncMock()
    proposals.pending_for_topic.return_value = [SimpleNamespace(proposal_msg_id=55)]

    async def _run() -> TurnOutcome:
        return TurnOutcome.FAILED

    await run_turn_with_confirm_lift(
        proposals, sender, _CHAT, _THREAD, log_extra={}, run=_run
    )
    restored = [
        c
        for c in sender.edit_message_reply_markup.await_args_list
        if c.args[2] == group_confirm_keyboard()
    ]
    assert restored == []


async def test_resolve_confirm_files_none_resolver_is_text_only() -> None:
    # No seam resolver wired → [] (text-only confirm), never a crash.
    assert await resolve_confirm_files(None, "kind=verdict", {}) == []


async def test_resolve_confirm_files_resolver_failure_degrades_to_text_only() -> None:
    # A resolver failure never blocks the confirm (human-first): [] + the ERROR
    # event pages the topic (`logging.md` §5) — the confirm posts text-only.
    async def _boom(_facts: str | None) -> list[tuple[str, str]]:
        raise RuntimeError("resolver broke")

    with structlog.testing.capture_logs() as logs:
        files = await resolve_confirm_files(_boom, "kind=verdict", {"case_id": 9})
    assert files == []
    assert any(
        e["event"] == "brain_dialog_confirm_files_failed" and e["case_id"] == 9
        for e in logs
    )
