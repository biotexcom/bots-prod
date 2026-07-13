from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from claude_agent_sdk.types import ResultMessage
from fakeredis.aioredis import FakeRedis

from apps.qa.providers.qa_provider import QAProvider
from libs.core.config import get_settings
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.capture.repo import BrainDialogsRepo

pytestmark = pytest.mark.asyncio


async def test_qa_provider_injects_six_plugin_roots_and_skills() -> None:
    get_settings.cache_clear()
    settings = get_settings()
    # send() automints a QA dialog → configure the mock pool so the awaited
    # find_or_create returns ids; drain flushes the fire-and-forget writes.
    pool = MagicMock()
    pool.fetchval = AsyncMock(return_value=1)
    pool.execute = AsyncMock()
    recorder = DialogRecorder(BrainDialogsRepo(pool))
    mgr = QAProvider().process_manager(
        settings, FakeRedis(decode_responses=True), recorder
    )

    captured: dict[str, Any] = {}

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        captured["options"] = options
        yield ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid-1",
            result="ok",
        )

    with patch("libs.llm.engine.claude_process_manager.query", fake):
        _ = [ev async for ev in mgr.send(7, "q", remember=False)]
    await recorder.drain()

    opts = captured["options"]
    plugin_paths = [p["path"] for p in opts.plugins]
    assert len(plugin_paths) == 6
    assert [p.rsplit("/", 1)[-1] for p in plugin_paths] == [
        "call",
        "potential",
        "qa",
        "webapp",
        "ad_telegram",
        "lab",
    ]
    assert opts.skills == "all"
    assert opts.tools == ["Skill"]
    assert opts.setting_sources == []
    assert "Read" in opts.disallowed_tools
