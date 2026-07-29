"""f7 Task 2: the engine's observer seams — the edit+cancel keyboard variant
(design §4.2, locked rule 3) and the `on_reply_posted` fate hook."""

from __future__ import annotations

from typing import cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup
from structlog.testing import capture_logs

from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    ObserverSeam,
    ReplyPosted,
    _cancel_keyboard,
    run_topic_turn,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import ManagerRole
from libs.telegram.media_albums import FilePair

_CHAT = -100500
_THREAD = 7


async def _noop_hook(_posted: ReplyPosted) -> None:
    """Presence-only seam for tests that never assert on the hook."""


def _deps(**over: object) -> BrainTurnDeps:
    base: dict[str, object] = {
        "bot": AsyncMock(),
        "manager": AsyncMock(),
        "state": FSMContext(
            storage=MemoryStorage(),
            key=StorageKey(bot_id=1, chat_id=_CHAT, user_id=_CHAT, thread_id=_THREAD),
        ),
        "target": DialogTarget(chat_id=_CHAT, thread_id=_THREAD),
        "dialog_key": 99,
        "output_language": "ru",
    }
    base.update(over)
    return BrainTurnDeps(**base)  # type: ignore[arg-type]


@pytest.fixture
def ctx() -> ToolContext:
    return ToolContext(
        telegram_id=1,
        role=ManagerRole.MANAGER,
        bot=AsyncMock(),
        container=MagicMock(),
    )


def _run_once(reply: str, error: str | None = None) -> AsyncMock:
    return AsyncMock(return_value=(reply, error))


async def _run(deps: BrainTurnDeps, ctx: ToolContext, reply: str) -> None:
    await deps.state.set_state(BrainDialogSG.in_dialog)
    cast(AsyncMock, deps.bot.send_message).return_value = MagicMock(message_id=101)
    with patch("libs.flows.brain_dialog.run_once", _run_once(reply)):
        await run_topic_turn(
            deps, prompt="x", tool_context=ctx, log_extra={}, pending_input=None
        )


def _sent_keyboard(deps: BrainTurnDeps) -> InlineKeyboardMarkup:
    call = cast(AsyncMock, deps.bot.send_message).await_args
    assert call is not None
    return cast(InlineKeyboardMarkup, call.kwargs["reply_markup"])


def _actions(kb: InlineKeyboardMarkup) -> list[list[str]]:
    return [
        [str(FlowStepCb.unpack(b.callback_data or "").step) for b in row]
        for row in kb.inline_keyboard
    ]


async def test_observer_non_confirm_reply_has_no_keyboard(
    ctx: ToolContext,
) -> None:
    # f8b §4.10 (row 22): an observer question is a PLAIN message — no buttons.
    deps = _deps(observer_seam=ObserverSeam(on_reply_posted=_noop_hook))
    await _run(deps, ctx, "Какой программе она подходит?")
    call = cast(AsyncMock, deps.bot.send_message).await_args
    assert call is not None
    assert call.kwargs["reply_markup"] is None


async def test_observer_question_not_tracked_for_cleanup(ctx: ToolContext) -> None:
    # f8b §4.10: questions are permanent correspondence — never appended to
    # dialog_msg_ids, so ✅/◀ cleanup cannot delete them.
    deps = _deps(observer_seam=ObserverSeam(on_reply_posted=_noop_hook))
    await _run(deps, ctx, "Какой программе она подходит?")
    data = await deps.state.get_data()
    assert data.get("dialog_msg_ids", []) == []


async def test_observer_confirm_has_single_blue_confirm_button(
    ctx: ToolContext,
) -> None:
    # F2-53 §3: ONE blue «Подтвердить», no edit, no cancel (RED against the
    # 3-button screen — probe 2026-07-24: rows were [[✅ Подтверждаю, ✏️ Исправить],
    # [◀ Отмена]]).
    deps = _deps(observer_seam=ObserverSeam(on_reply_posted=_noop_hook))
    await _run(deps, ctx, "Записываю вердикт\n[[CONFIRM]]")
    kb = _sent_keyboard(deps)
    assert _actions(kb) == [[FlowStepAction.CONFIRM]]
    assert kb.inline_keyboard[0][0].text == "✅ Подтвердить"
    data = await deps.state.get_data()
    assert data.get("dialog_msg_ids") == [101]


async def test_observer_confirm_with_one_evidence_file(ctx: ToolContext) -> None:
    # F2-53 §3 + ДОП-2: show the subject in the message — 1 file → captioned
    # file + the button, ONE message.
    async def files(_facts: str | None) -> list[FilePair]:
        return [("fid9", "photo")]

    deps = _deps(
        observer_seam=ObserverSeam(on_reply_posted=_noop_hook, confirm_files=files)
    )
    cast(AsyncMock, deps.bot.send_photo).return_value = MagicMock(message_id=77)
    await _run(deps, ctx, 'Отказ — файл.\n[[FACTS: {"kind": "verdict"}]]\n[[CONFIRM]]')
    sent_photo = cast(AsyncMock, deps.bot.send_photo).await_args
    assert sent_photo is not None
    kwargs = sent_photo.kwargs
    assert kwargs["photo"] == "fid9"
    assert kwargs["reply_markup"] is not None
    data = await deps.state.get_data()
    assert data.get("dialog_msg_ids") == [77]


async def test_reply_marker_threads_reply_parameters(ctx: ToolContext) -> None:
    # F2-12: a known id → reply_parameters on the reply.
    deps = _deps(
        observer_seam=ObserverSeam(
            on_reply_posted=_noop_hook, reply_targets=frozenset({211})
        )
    )
    await _run(deps, ctx, "Уточняю.\n[[REPLY: #211]]")
    sent = cast(AsyncMock, deps.bot.send_message).await_args
    assert sent is not None
    rp = sent.kwargs["reply_parameters"]
    assert rp is not None and rp.message_id == 211
    assert rp.allow_sending_without_reply is True


async def test_foreign_reply_id_is_ignored_with_warning(ctx: ToolContext) -> None:
    # F2-12: the authorized_by_message_id precedent — foreign id → ignore + WARN.
    deps = _deps(
        observer_seam=ObserverSeam(
            on_reply_posted=_noop_hook, reply_targets=frozenset({211})
        )
    )
    with capture_logs() as logs:
        await _run(deps, ctx, "Уточняю.\n[[REPLY: #999]]")
    sent = cast(AsyncMock, deps.bot.send_message).await_args
    assert sent is not None
    rp = sent.kwargs["reply_parameters"]
    assert rp is None
    assert any(e["event"] == "brain_dialog_reply_rejected" for e in logs)


async def test_on_reply_posted_called_with_body_confirm_flag_facts_and_ids(
    ctx: ToolContext,
) -> None:
    seen: list[ReplyPosted] = []

    async def hook(posted: ReplyPosted) -> None:
        seen.append(posted)

    deps = _deps(observer_seam=ObserverSeam(on_reply_posted=hook))
    await _run(
        deps,
        ctx,
        'Записываю вердикт\n[[FACTS: {"kind": "verdict"}]]\n[[CONFIRM]]',
    )
    assert len(seen) == 1
    posted = seen[0]
    assert posted.is_confirm is True
    assert posted.facts_raw == '{"kind": "verdict"}'
    assert posted.msg_ids == (101,)
    assert "Записываю вердикт" in posted.body


async def test_on_reply_posted_not_called_on_silent_pass(ctx: ToolContext) -> None:
    seen: list[ReplyPosted] = []

    async def hook(posted: ReplyPosted) -> None:
        seen.append(posted)

    deps = _deps(observer_seam=ObserverSeam(on_reply_posted=hook))
    await _run(deps, ctx, "[[SILENT: staff chatter]]")
    assert seen == []
    cast(AsyncMock, deps.bot.send_message).assert_not_called()


async def test_dm_default_keyboard_unchanged(ctx: ToolContext) -> None:
    """G5: `observer_seam` omitted → the DM cancel-only keyboard, byte-identical."""
    deps = _deps()
    await _run(deps, ctx, "❓ Какая программа?")
    assert _sent_keyboard(deps) == _cancel_keyboard()
