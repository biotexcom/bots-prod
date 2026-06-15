from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.mcp.registry import ToolContext
from libs.models.enums import ManagerRole
from libs.services import claude_runner


@pytest.mark.asyncio
async def test_run_once_passes_tool_context_to_send() -> None:
    captured: dict[str, Any] = {}

    def gen(*_a: Any, **k: Any) -> Any:
        captured["tool_context"] = k.get("tool_context")
        from libs.services.claude_process_manager import StreamEvent

        async def _inner() -> AsyncIterator[StreamEvent]:
            if k.get("on_init"):
                k["on_init"]()
            yield StreamEvent(kind="end", text="hi")

        return _inner()

    pm = MagicMock()
    pm.send = gen

    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=10)
    ctx = ToolContext(
        telegram_id=5, role=ManagerRole.OWNER, bot=bot, container=MagicMock()
    )

    answer, err = await claude_runner.run_once(bot, 5, pm, "q", tool_context=ctx)
    assert answer == "hi"
    assert err is None
    assert captured["tool_context"] is ctx
