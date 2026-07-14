"""ф5 §4.18-A5: `[[SILENT: <reason>]]` — the fifth marker of the engine family.

A group room is mostly people talking to each other; the brain must be able to
say «I deliberately stay out of this turn» instead of posting filler. A whole
silent reply posts NOTHING and reopens input; a marker mixed with a body
violates «one reply, one type» — the line is dropped and the body delivered.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import structlog.testing
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    feed_input,
    split_silent_line,
)
from libs.llm.engine.claude_runner import drain_pending_streams
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import ManagerRole


@pytest.fixture
def engine_deps() -> BrainTurnDeps:
    return BrainTurnDeps(
        bot=AsyncMock(),
        manager=AsyncMock(),
        state=FSMContext(
            storage=MemoryStorage(),
            key=StorageKey(bot_id=1, chat_id=1, user_id=1),
        ),
        target=DialogTarget(chat_id=1, thread_id=7),
        dialog_key=1,
        output_language="ru",
    )


@pytest.fixture
def ctx() -> ToolContext:
    return ToolContext(
        telegram_id=1,
        role=ManagerRole.MANAGER,
        bot=AsyncMock(),
        container=MagicMock(),
    )


def test_split_silent_line_is_structural() -> None:
    body, reason = split_silent_line("[[SILENT: врач говорит с медсестрой]]")
    assert reason == "врач говорит с медсестрой"
    assert body == ""

    body, reason = split_silent_line("текст с [[SILENT: x]] внутри строки")
    assert reason is None  # whole-line only, like every marker in the family
    assert body == "текст с [[SILENT: x]] внутри строки"

    body, reason = split_silent_line("Ответ врачу.\n[[SILENT: почему-то]]")
    assert reason == "почему-то"
    assert body == "Ответ врачу."


async def test_whole_silent_reply_posts_nothing(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with (
        patch(
            "libs.flows.brain_dialog.run_once",
            AsyncMock(return_value=("[[SILENT: они говорят между собой]]", None)),
        ),
        structlog.testing.capture_logs() as logs,
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()

    engine_deps.bot.send_message.assert_not_awaited()
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state
    silent = [e for e in logs if e["event"] == "brain_dialog_silent_pass"]
    assert silent and silent[0]["reason"] == "они говорят между собой"


async def test_mixed_marker_and_body_delivers_the_body_with_a_warning(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    reply = "❓ На чём основано решение?\n[[SILENT: передумал]]"
    with (
        patch(
            "libs.flows.brain_dialog.run_once", AsyncMock(return_value=(reply, None))
        ),
        structlog.testing.capture_logs() as logs,
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()

    sent = engine_deps.bot.send_message.call_args_list[-1].kwargs
    assert sent["text"] == "❓ На чём основано решение?"
    assert "[[SILENT:" not in sent["text"]  # the raw marker never reaches a human
    assert any(e["event"] == "brain_dialog_silent_line_ignored" for e in logs)


async def test_normal_reply_is_unchanged(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # The additive-marker guarantee: a turn with no [[SILENT:]] behaves exactly
    # as before (existing surfaces unaffected).
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Вердикт: сначала лечение.\n[[CONFIRM]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()

    sent = engine_deps.bot.send_message.call_args_list[-1].kwargs
    assert sent["text"] == "Вердикт: сначала лечение."
    data = await engine_deps.state.get_data()
    assert data["confirm_body"] == "Вердикт: сначала лечение."
