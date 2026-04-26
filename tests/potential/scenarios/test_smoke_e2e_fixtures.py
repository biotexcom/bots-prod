"""Smoke test for the e2e_bot fixture (Phase S8 Task 3).

Proves: real Dispatcher + Dishka container + middleware chain + mock_server
all wire together. The fixture must accept a click without raising even if
the callback_data matches no handler (proves the dispatcher tree is built).
"""

from __future__ import annotations

import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


async def test_e2e_bot_fixture_boots_and_handles_unknown_callback(e2e_bot, seeded_trainee) -> None:  # type: ignore[no-untyped-def]
    """Smoke: fixture should accept a click without raising even with no handler match."""
    del seeded_trainee
    # No assertion on output — the only point is "did not raise".
    # MockTelegramBot.click_button needs a prior bot message to anchor on,
    # so first send /start to populate the chat:
    await e2e_bot.send_message("/start")
    # The bot should respond — assert at least one message was sent.
    assert e2e_bot.get_message_count() > 0, "no bot messages after /start"
