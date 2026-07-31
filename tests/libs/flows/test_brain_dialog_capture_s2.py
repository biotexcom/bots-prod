"""S2 (design): one framed brain dialog spanning two input turns + a confirm
leaves ONE brain_dialogs row with ≥4 turns (message, brain_reply, message
["CONFIRMED"], brain_reply) and outcome='confirmed'. REAL ClaudeProcessManager
(query patched) + real recorder over the worker DB + the real frame — the full
engine↔frame integration the mocked-manager E2E (Task 11) cannot show."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import asyncpg
import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from claude_agent_sdk.types import ResultMessage

from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    confirm_turn,
    feed_input,
)
from libs.llm.capture.model import DialogMeta
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.capture.repo import BrainDialogsRepo
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.claude_runner import drain_pending_streams
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import ManagerRole, Surface

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


def _result(text: str) -> ResultMessage:
    return ResultMessage(
        subtype="success",
        duration_ms=1,
        duration_api_ms=1,
        is_error=False,
        num_turns=1,
        session_id="sid",
        result=text,
    )


async def test_s2_one_dialog_four_turns_confirmed(
    tmp_path: Any, test_pool: asyncpg.Pool
) -> None:
    (tmp_path / "CLAUDE.md").write_text("ROLE reader", encoding="utf-8")
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    manager = ClaudeProcessManager(
        cwd=str(tmp_path),
        brain_dir=str(tmp_path),
        recorder=recorder,
        surface=Surface.MANAGER_ANALYSES,
    )
    tid = 5
    frid = f"f-{uuid4()}"
    meta = DialogMeta(
        surface=Surface.MANAGER_ANALYSES,
        party="manager",
        flow_run_id=frid,
        initiator_id=tid,
        dialog_key=tid,
    )
    bot = AsyncMock()
    bot.send_message.return_value = SimpleNamespace(message_id=1)
    deps = BrainTurnDeps(
        bot=bot,
        manager=manager,
        state=FSMContext(
            storage=MemoryStorage(),
            key=StorageKey(bot_id=1, chat_id=tid, user_id=tid),
        ),
        target=DialogTarget(chat_id=tid),
        dialog_key=tid,
        output_language="ru",
        capture_meta=meta,
    )
    ctx = ToolContext(
        telegram_id=tid, role=ManagerRole.MANAGER, bot=bot, container=MagicMock()
    )

    replies = iter(
        ["анализы приняты", "Отправляю в лабораторию\n[[CONFIRM]]", "готово"]
    )

    async def fake_query(*, prompt: Any, options: Any) -> Any:
        yield _result(next(replies))

    await deps.state.set_state(BrainDialogSG.in_dialog)
    with (
        patch("libs.llm.engine.claude_process_manager.query", fake_query),
        patch(
            "libs.flows.brain_reply_send.send_llm_text",
            AsyncMock(return_value=[SimpleNamespace(message_id=200)]),
        ),
    ):
        await feed_input(deps, prompt="INPUT: анализы", tool_context=ctx, log_extra={})
        await drain_pending_streams()
        await feed_input(
            deps, prompt="INPUT: подтверди", tool_context=ctx, log_extra={}
        )
        await drain_pending_streams()
        await confirm_turn(
            deps,
            tool_context=ctx,
            outcome_ok=AsyncMock(return_value=True),
            on_success=AsyncMock(),
            log_extra={},
        )
    await recorder.drain()

    dialogs = await test_pool.fetch(
        "SELECT id, outcome, ended_at, context FROM call_bot.brain_dialogs"
        " WHERE flow_run_id = $1",
        frid,
    )
    assert len(dialogs) == 1  # ONE dialog for the whole conversation
    row = dialogs[0]
    assert row["outcome"] == "confirmed"
    assert row["ended_at"] is not None
    assert row["context"]["model"] == "sonnet"
    assert row["context"]["brain_version"]  # sha256[:12], non-empty

    turns = await test_pool.fetch(
        "SELECT seq, kind, payload FROM call_bot.brain_dialog_turns"
        " WHERE dialog_id = $1 ORDER BY seq",
        row["id"],
    )
    # Two input turns + the confirm = 3 sends → 6 turns (≥4, CONFIRMED visible).
    assert [t["kind"] for t in turns] == [
        "message",
        "brain_reply",
        "message",
        "brain_reply",
        "message",
        "brain_reply",
    ]
    assert "INPUT: анализы" in turns[0]["payload"]["prompt"]
    assert turns[4]["payload"]["prompt"] == "CONFIRMED"  # the S2 CONFIRMED anchor
