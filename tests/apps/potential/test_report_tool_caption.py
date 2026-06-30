"""§11.2: the mode=file success path sends the .xlsx WITH a caption and records
the delivered message id on the ToolContext side-channel; the empty-window and
failure branches leave the signal unset (so Claude still narrates them)."""

from __future__ import annotations

import json
from typing import cast
from unittest.mock import AsyncMock, MagicMock

import pytest

from apps.potential.errors import ReportBuildError
from apps.potential.mcp_tools import _run
from apps.potential.models.report import ReportFile
from libs.llm.mcp.registry import ToolContext, ToolSignals
from libs.models.enums import ManagerRole


def _ctx(svc: AsyncMock, signals: ToolSignals) -> ToolContext:
    container = MagicMock()
    container.get = AsyncMock(return_value=svc)
    bot = AsyncMock()
    bot.send_document.return_value = MagicMock(message_id=999)
    bot.send_message.return_value = MagicMock(message_id=777)
    return ToolContext(
        telegram_id=7,
        role=ManagerRole.OWNER,
        bot=bot,
        container=container,
        signals=signals,
    )


@pytest.mark.asyncio
async def test_file_sent_with_caption_and_records_signal() -> None:
    svc = AsyncMock()
    svc.build_file.return_value = ReportFile(filename="r.xlsx", data=b"x")
    signals = ToolSignals()
    ctx = _ctx(svc, signals)
    out = await _run(
        {
            "start": "2026-06-01",
            "end": "2026-06-15",
            "mode": "file",
            "period_label": "за июнь",
        },
        ctx,
    )
    assert out.get("is_error") is not True
    send_doc = cast(AsyncMock, ctx.bot.send_document)
    send_doc.assert_awaited_once()
    assert send_doc.await_args is not None
    caption = send_doc.await_args.kwargs["caption"]
    assert "за июнь" in caption
    assert signals.delivered_message_id == 999  # the file id was recorded


@pytest.mark.asyncio
async def test_empty_window_leaves_signal_unset() -> None:
    svc = AsyncMock()
    svc.build_file.return_value = None
    signals = ToolSignals()
    ctx = _ctx(svc, signals)
    out = await _run({"start": "2026-06-01", "end": "2026-06-15", "mode": "file"}, ctx)
    assert out.get("is_error") is not True
    cast(AsyncMock, ctx.bot.send_document).assert_not_awaited()
    assert signals.delivered_message_id is None  # Claude still narrates "no girls"


@pytest.mark.asyncio
async def test_build_failure_delivers_fixed_apology_and_records_signal() -> None:
    svc = AsyncMock()
    svc.build_file.side_effect = ReportBuildError("boom")
    signals = ToolSignals()
    ctx = _ctx(svc, signals)
    out = await _run({"start": "2026-06-01", "end": "2026-06-15", "mode": "file"}, ctx)
    assert out.get("is_error") is True
    # The tool delivers a FIXED bilingual apology itself (deterministic — not via
    # Claude's paraphrase) and records its id so the handler suppresses a duplicate.
    cast(AsyncMock, ctx.bot.send_message).assert_awaited_once()
    assert signals.delivered_message_id == 777


@pytest.mark.asyncio
async def test_build_failure_apology_send_failure_falls_back() -> None:
    # If even the apology send fails, the tool returns a Claude-relayed is_error
    # text (still topic-logged) instead of crashing the tool call.
    from aiogram.exceptions import TelegramAPIError
    from aiogram.methods import SendMessage

    svc = AsyncMock()
    svc.build_file.side_effect = ReportBuildError("boom")
    signals = ToolSignals()
    ctx = _ctx(svc, signals)
    cast(AsyncMock, ctx.bot.send_message).side_effect = TelegramAPIError(
        method=SendMessage(chat_id=7, text="x"), message="down"
    )
    out = await _run({"start": "2026-06-01", "end": "2026-06-15", "mode": "file"}, ctx)
    assert out.get("is_error") is True
    assert signals.delivered_message_id is None  # nothing delivered → Claude narrates


@pytest.mark.asyncio
async def test_invalid_date_returns_clarify_not_error() -> None:
    # A malformed Claude-supplied date is a clarification case, not a failure:
    # the tool returns a `clarify:` text (NOT is_error) and never touches the
    # service. The `clarify:` prefix is what the brain keys on to ask the owner.
    svc = AsyncMock()
    ctx = _ctx(svc, ToolSignals())
    out = await _run({"start": "not-a-date", "end": "2026-06-15"}, ctx)
    assert out["content"][0]["text"].startswith("clarify:")
    assert out.get("is_error") is not True
    svc.build_file.assert_not_awaited()
    svc.compact_data.assert_not_awaited()


@pytest.mark.asyncio
async def test_mode_data_returns_json_payload() -> None:
    # mode=data returns compact_data as a JSON text block (Claude answers
    # pointwise) — it must NOT build/send a file.
    svc = AsyncMock()
    svc.compact_data.return_value = {"Сабина": {"girls": [], "summary": {}}}
    ctx = _ctx(svc, ToolSignals())
    out = await _run({"start": "2026-06-01", "end": "2026-06-15", "mode": "data"}, ctx)
    assert out.get("is_error") is not True
    assert json.loads(out["content"][0]["text"]) == {
        "Сабина": {"girls": [], "summary": {}}
    }
    svc.compact_data.assert_awaited_once()
    svc.build_file.assert_not_awaited()
