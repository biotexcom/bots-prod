"""
Mock Telegram Server for integration testing.

Provides a fake Telegram Bot API server that accepts requests locally,
eliminating network calls and making tests fast and deterministic.

Includes forum topic support for koki-bot group topic testing.

Usage:
    from tests.mock_server import MockTelegramBot, MockBot

    async def test_bot_sends_message():
        dp = Dispatcher(storage=MemoryStorage())
        dp.include_router(some_router)

        async with MockTelegramBot(dp) as mock_bot:
            await mock_bot.send_message("/start")
            assert "Добро пожаловать" in mock_bot.get_last_text()

    async def test_forum_topics():
        async with MockBot() as mock:
            topic = await mock.bot.create_forum_topic(
                chat_id=-1001234567890,
                name="Test Topic",
            )
            assert topic.message_thread_id > 0
"""

from tests.mock_server.chat_state import (
    ChatState,
    ForumTopic,
    MessageDraft,
    StoredMessage,
)
from tests.mock_server.client import (
    ButtonNotFoundError,
    MockBot,
    MockTelegramBot,
    NoMessagesError,
)
from tests.mock_server.helpers import (
    ButtonStyle,
    assert_button_style,
    assert_callback_answered_with_text,
    assert_callback_data_under_limit,
    assert_inline_button_styles,
    assert_inline_keyboard_grid,
    assert_last_edit_parse_mode,
    assert_message_html_bold,
    assert_no_button_styles_red_unless_zero,
    assert_no_unhandled_errors,
    last_edit_message,
    seed_fsm_state,
    simulate_legacy_s5b_session,
)
from tests.mock_server.profile_state import BotProfile
from tests.mock_server.server import FakeTelegramServer
from tests.mock_server.tracker import RequestTracker, TrackedRequest
from tests.mock_server.updates import UpdateBuilder
from tests.mock_server.validators import (
    ValidationError,
    validate_callback_data_size,
    validate_caption_length,
    validate_html_parse_mode,
    validate_text_length,
)

__all__ = [
    "BotProfile",
    "ButtonNotFoundError",
    "ButtonStyle",
    "ChatState",
    "FakeTelegramServer",
    "ForumTopic",
    "MessageDraft",
    "MockBot",
    "MockTelegramBot",
    "NoMessagesError",
    "RequestTracker",
    "StoredMessage",
    "TrackedRequest",
    "UpdateBuilder",
    "ValidationError",
    "assert_button_style",
    "assert_callback_answered_with_text",
    "assert_callback_data_under_limit",
    "assert_inline_button_styles",
    "assert_inline_keyboard_grid",
    "assert_last_edit_parse_mode",
    "assert_message_html_bold",
    "assert_no_button_styles_red_unless_zero",
    "assert_no_unhandled_errors",
    "last_edit_message",
    "seed_fsm_state",
    "simulate_legacy_s5b_session",
    "validate_callback_data_size",
    "validate_caption_length",
    "validate_html_parse_mode",
    "validate_text_length",
]
