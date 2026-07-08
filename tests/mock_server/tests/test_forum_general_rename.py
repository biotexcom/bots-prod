"""Mock parity for editGeneralForumTopic (item 13, fix-2a T9).

The board consolidates onto Telegram's built-in General topic renamed to
«Анализы» (thread 1). The mock must route + statefully apply the rename, else
item 13's bootstrap would silently no-op in tests.
"""

from collections.abc import AsyncIterator

import pytest

from tests.mock_server import MockTelegramBot
from tests.mock_server.chat_state import GENERAL_THREAD_ID

GROUP_ID = -1001234567890


@pytest.fixture
async def lab_bot() -> AsyncIterator[MockTelegramBot]:
    async with MockTelegramBot(
        None,  # type: ignore[arg-type]  # no dispatcher — drive the API directly
        user_id=999,
        chat_id=GROUP_ID,
        chat_type="supergroup",
    ) as bot:
        yield bot


async def test_edit_general_forum_topic_renames_general(
    lab_bot: MockTelegramBot,
) -> None:
    ok = await lab_bot.bot.edit_general_forum_topic(chat_id=GROUP_ID, name="Анализы")
    assert ok is True
    general = lab_bot.chat_state.get_forum_topic(GROUP_ID, GENERAL_THREAD_ID)
    assert general is not None and general.name == "Анализы"
