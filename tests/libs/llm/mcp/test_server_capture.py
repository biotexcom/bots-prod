"""ф2 §4.6: the MCP _handler records a tool_call before run and a tool_result
after (success OR crash), gated on ctx.signals.capture. Real recorder over the
worker DB; the wrapped @tool handler is grabbed via the monkeypatch-capture
idiom of test_server.py:68–90."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import asyncpg
import pytest

from libs.llm.capture.model import DialogMeta, DialogOutcome
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.capture.repo import BrainDialogsRepo
from libs.llm.mcp.registry import (
    AssistantTool,
    ToolContext,
    clear_registry,
    register_tool,
)
from libs.llm.mcp.server import build_assistant_server
from libs.models.enums import Surface

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


@pytest.fixture(autouse=True)
def _clean() -> Iterator[None]:
    clear_registry()
    yield
    clear_registry()


def _lab_meta(dialog_key: int) -> DialogMeta:
    return DialogMeta(
        surface=Surface.LAB_OPERATOR,
        party="lab",
        flow_run_id=f"f-{uuid4()}",
        initiator_id=3,
        dialog_key=dialog_key,
    )


def _register_tool(run: Any) -> None:
    register_tool(
        AssistantTool(
            name="echo_probe",
            description="x",
            input_schema={"type": "object", "properties": {}},
            roles=frozenset(),
            run=run,
            surfaces=frozenset({Surface.LAB_OPERATOR}),
        )
    )


def _grab_handler(monkeypatch: pytest.MonkeyPatch, ctx: ToolContext) -> Any:
    from libs.llm.mcp import server as srv

    captured: dict[str, Any] = {}
    monkeypatch.setattr(
        srv,
        "create_sdk_mcp_server",
        lambda name, tools: captured.setdefault("tools", tools) or MagicMock(),
    )
    server, _names = build_assistant_server(ctx)
    assert server is not None
    return captured["tools"][0].handler


def _lab_ctx(handle: Any, *, with_capture: bool) -> ToolContext:
    ctx = ToolContext(
        telegram_id=3,
        bot=MagicMock(),
        container=MagicMock(),
        surface=Surface.LAB_OPERATOR,
    )
    if with_capture:
        ctx.signals.capture = handle
        ctx.signals.dialog_id = handle.dialog_id
    return ctx


async def test_handler_records_tool_call_and_result(
    monkeypatch: pytest.MonkeyPatch, test_pool: asyncpg.Pool
) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_lab_meta(77))
    _register_tool(
        AsyncMock(return_value={"content": [{"type": "text", "text": "ok"}]})
    )
    handler = _grab_handler(monkeypatch, _lab_ctx(handle, with_capture=True))
    await handler({"a": 1})
    handle.close(DialogOutcome.ANSWERED)
    await recorder.drain()
    rows = await test_pool.fetch(
        "SELECT kind, payload FROM call_bot.brain_dialog_turns"
        " WHERE dialog_id = $1 ORDER BY seq",
        handle.dialog_id,
    )
    assert [r["kind"] for r in rows] == ["tool_call", "tool_result"]
    assert rows[0]["payload"] == {"tool": "echo_probe", "args": {"a": 1}}
    assert rows[1]["payload"]["is_error"] is False
    assert rows[1]["payload"]["text"] == "ok"


async def test_result_over_cap_stored_by_reference(
    monkeypatch: pytest.MonkeyPatch, test_pool: asyncpg.Pool
) -> None:
    big = "x" * 9000
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_lab_meta(78))
    _register_tool(AsyncMock(return_value={"content": [{"type": "text", "text": big}]}))
    handler = _grab_handler(monkeypatch, _lab_ctx(handle, with_capture=True))
    await handler({})
    handle.close(DialogOutcome.ANSWERED)
    await recorder.drain()
    row = await test_pool.fetchrow(
        "SELECT payload FROM call_bot.brain_dialog_turns"
        " WHERE dialog_id = $1 AND kind = 'tool_result'",
        handle.dialog_id,
    )
    assert row is not None
    payload = row["payload"]
    assert payload["by_reference"] is True
    assert payload["size"] == 9000
    assert len(payload["text_head"]) == 500
    assert "text" not in payload


async def test_result_at_cap_8000_stays_inline(
    monkeypatch: pytest.MonkeyPatch, test_pool: asyncpg.Pool
) -> None:
    text = "x" * 8000  # EXACTLY the cap → inline (the boundary is `<=`)
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_lab_meta(80))
    _register_tool(
        AsyncMock(return_value={"content": [{"type": "text", "text": text}]})
    )
    handler = _grab_handler(monkeypatch, _lab_ctx(handle, with_capture=True))
    await handler({})
    handle.close(DialogOutcome.ANSWERED)
    await recorder.drain()
    row = await test_pool.fetchrow(
        "SELECT payload FROM call_bot.brain_dialog_turns"
        " WHERE dialog_id = $1 AND kind = 'tool_result'",
        handle.dialog_id,
    )
    assert row is not None
    payload = row["payload"]
    assert payload["size"] == 8000
    assert payload["text"] == text  # stored inline, NOT by reference
    assert "by_reference" not in payload


async def test_result_one_over_cap_8001_by_reference(
    monkeypatch: pytest.MonkeyPatch, test_pool: asyncpg.Pool
) -> None:
    text = "x" * 8001  # one char over → flips to by_reference
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_lab_meta(81))
    _register_tool(
        AsyncMock(return_value={"content": [{"type": "text", "text": text}]})
    )
    handler = _grab_handler(monkeypatch, _lab_ctx(handle, with_capture=True))
    await handler({})
    handle.close(DialogOutcome.ANSWERED)
    await recorder.drain()
    row = await test_pool.fetchrow(
        "SELECT payload FROM call_bot.brain_dialog_turns"
        " WHERE dialog_id = $1 AND kind = 'tool_result'",
        handle.dialog_id,
    )
    assert row is not None
    payload = row["payload"]
    assert payload["size"] == 8001
    assert payload["by_reference"] is True
    assert "text" not in payload


async def test_no_capture_records_nothing(
    monkeypatch: pytest.MonkeyPatch, test_pool: asyncpg.Pool
) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_lab_meta(79))  # a dialog exists, but unlinked
    _register_tool(
        AsyncMock(return_value={"content": [{"type": "text", "text": "ok"}]})
    )
    handler = _grab_handler(monkeypatch, _lab_ctx(handle, with_capture=False))
    await handler({"a": 1})
    handle.close(DialogOutcome.ANSWERED)
    await recorder.drain()
    rows = await test_pool.fetch(
        "SELECT kind FROM call_bot.brain_dialog_turns WHERE dialog_id = $1",
        handle.dialog_id,
    )
    assert rows == []


async def test_tool_crash_still_records_result(
    monkeypatch: pytest.MonkeyPatch, test_pool: asyncpg.Pool
) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_lab_meta(80))
    _register_tool(AsyncMock(side_effect=RuntimeError("boom")))
    handler = _grab_handler(monkeypatch, _lab_ctx(handle, with_capture=True))
    out = await handler({})
    assert out["is_error"] is True  # SDK-consumed crash result
    handle.close(DialogOutcome.ERROR)
    await recorder.drain()
    rows = await test_pool.fetch(
        "SELECT kind, payload FROM call_bot.brain_dialog_turns"
        " WHERE dialog_id = $1 ORDER BY seq",
        handle.dialog_id,
    )
    assert [r["kind"] for r in rows] == ["tool_call", "tool_result"]
    assert rows[1]["payload"]["is_error"] is True
