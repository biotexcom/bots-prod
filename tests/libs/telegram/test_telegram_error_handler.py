"""Tests for TelegramErrorHandler — Telegram logging handler."""

import logging
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot

from libs.telegram.telegram_error_handler import (
    TelegramErrorHandler,
    setup_telegram_error_handler,
)


@pytest.fixture
def bot() -> AsyncMock:
    return AsyncMock(spec=Bot)


@pytest.fixture
def handler(bot: AsyncMock) -> TelegramErrorHandler:
    return TelegramErrorHandler(bot, chat_id=-100123, topic_id=5)


class TestFormatRecord:
    """Unit tests for _format_record static method."""

    def test_includes_level_and_location(self, handler: TelegramErrorHandler) -> None:
        record = logging.LogRecord(
            name="test",
            level=logging.ERROR,
            pathname="app.py",
            lineno=42,
            msg="something broke",
            args=(),
            exc_info=None,
        )
        text = handler._format_record(record)
        assert "<b>ERROR</b>" in text
        assert "<code>app.py:42</code>" in text
        assert "<code>something broke</code>" in text

    def test_includes_traceback(self, handler: TelegramErrorHandler) -> None:
        import sys

        try:
            raise ValueError("test error")
        except ValueError:
            exc_info = sys.exc_info()
        record = logging.LogRecord(
            name="test",
            level=logging.ERROR,
            pathname="app.py",
            lineno=10,
            msg="oops",
            args=(),
            exc_info=exc_info,
        )
        text = handler._format_record(record)
        assert "<pre>" in text
        assert "ValueError" in text
        assert "test error" in text

    def test_truncates_long_traceback(self, handler: TelegramErrorHandler) -> None:
        import sys

        try:
            raise ValueError("x" * 3000)
        except ValueError:
            exc_info = sys.exc_info()
        record = logging.LogRecord(
            name="test",
            level=logging.ERROR,
            pathname="app.py",
            lineno=10,
            msg="oops",
            args=(),
            exc_info=exc_info,
        )
        text = handler._format_record(record)
        assert "..." in text

    def test_no_traceback_without_exc_info(self, handler: TelegramErrorHandler) -> None:
        record = logging.LogRecord(
            name="test",
            level=logging.ERROR,
            pathname="app.py",
            lineno=10,
            msg="simple error",
            args=(),
            exc_info=None,
        )
        text = handler._format_record(record)
        assert "<pre>" not in text

    def test_truncates_at_4000(self, handler: TelegramErrorHandler) -> None:
        record = logging.LogRecord(
            name="test",
            level=logging.ERROR,
            pathname="app.py",
            lineno=10,
            msg="x" * 5000,
            args=(),
            exc_info=None,
        )
        text = handler._format_record(record)
        assert len(text) <= 4000


class TestSetup:
    """Tests for setup_telegram_error_handler."""

    def test_attaches_handler(self, bot: AsyncMock) -> None:
        root = logging.getLogger("test_attach_handler")
        initial_count = len(root.handlers)
        handler = TelegramErrorHandler(bot, chat_id=-100, topic_id=5)
        root.addHandler(handler)
        assert len(root.handlers) == initial_count + 1
        root.removeHandler(handler)

    def test_setup_noop_if_no_chat_id(self, bot: AsyncMock) -> None:
        root = logging.getLogger()
        initial_count = len(root.handlers)
        setup_telegram_error_handler(bot, chat_id=0, topic_id=5)
        assert len(root.handlers) == initial_count

    def test_setup_noop_if_no_topic_id(self, bot: AsyncMock) -> None:
        root = logging.getLogger()
        initial_count = len(root.handlers)
        setup_telegram_error_handler(bot, chat_id=-100, topic_id=0)
        assert len(root.handlers) == initial_count

    def test_setup_adds_handler(self, bot: AsyncMock) -> None:
        root = logging.getLogger()
        initial_count = len(root.handlers)
        setup_telegram_error_handler(bot, chat_id=-100, topic_id=5)
        assert len(root.handlers) == initial_count + 1
        # Cleanup
        added = [h for h in root.handlers if isinstance(h, TelegramErrorHandler)]
        for h in added:
            root.removeHandler(h)


class TestDuplicateSuppression:
    """Test that identical consecutive messages are suppressed."""

    async def test_duplicate_suppressed(self, handler: TelegramErrorHandler) -> None:
        record = logging.LogRecord(
            name="test",
            level=logging.ERROR,
            pathname="app.py",
            lineno=10,
            msg="same error",
            args=(),
            exc_info=None,
        )
        bot_mock = handler._bot
        assert isinstance(bot_mock, AsyncMock)
        # First send
        await handler._send(record)
        assert bot_mock.send_message.call_count == 1

        # Second send — same message, suppressed
        await handler._send(record)
        assert bot_mock.send_message.call_count == 1
