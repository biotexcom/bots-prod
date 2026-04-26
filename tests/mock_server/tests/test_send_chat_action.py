"""sendChatAction tracking + ok response (Phase S8 Task 1.2)."""

from __future__ import annotations

import pytest

from tests.mock_server import MockBot


@pytest.mark.asyncio
async def test_send_chat_action_returns_ok_and_is_tracked() -> None:
    async with MockBot() as mock:
        ok = await mock.bot.send_chat_action(chat_id=123, action="typing")
        assert ok is True
        actions = [r for r in mock.tracker.requests if r.method == "sendChatAction"]
        assert len(actions) == 1
        assert actions[0].data["action"] == "typing"
        assert int(actions[0].data["chat_id"]) == 123
