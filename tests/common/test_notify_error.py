"""Tests for shared notify_error_topic function."""

from unittest.mock import AsyncMock

import pytest

from call_bot.common.notify_error import format_error_message, notify_error_topic
from libs.config import CallBotConfig, Settings


def _make_settings(
    *, topic_group_id: int | None = -100, error_topic_id: int | None = 1
) -> Settings:
    return Settings(
        bot_token="t",
        supabase_url="http://x",
        supabase_key="k",
        debug=True,
        call=CallBotConfig(
            topic_group_id=topic_group_id, error_topic_id=error_topic_id
        ),
    )


class TestNotifyErrorTopic:
    @pytest.mark.asyncio
    async def test_sends_to_error_topic(self) -> None:
        bot = AsyncMock()
        settings = _make_settings(topic_group_id=-1001234, error_topic_id=797)
        await notify_error_topic(bot, settings, "test error")
        bot.send_message.assert_called_once()
        call_kw = bot.send_message.call_args.kwargs
        assert call_kw["chat_id"] == -1001234
        assert call_kw["message_thread_id"] == 797
        assert "test error" in call_kw["text"]

    @pytest.mark.asyncio
    async def test_skips_when_no_owner_group(self) -> None:
        bot = AsyncMock()
        settings = _make_settings(topic_group_id=None)
        await notify_error_topic(bot, settings, "err")
        bot.send_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_skips_when_no_error_topic(self) -> None:
        bot = AsyncMock()
        settings = _make_settings(error_topic_id=None)
        await notify_error_topic(bot, settings, "err")
        bot.send_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_never_raises_on_send_failure(self) -> None:
        bot = AsyncMock()
        bot.send_message.side_effect = Exception("network down")
        settings = _make_settings()
        # Must not raise
        await notify_error_topic(bot, settings, "err")

    @pytest.mark.asyncio
    async def test_truncates_long_text(self) -> None:
        bot = AsyncMock()
        settings = _make_settings()
        long_text = "x" * 5000
        await notify_error_topic(bot, settings, long_text)
        sent_text = bot.send_message.call_args.kwargs["text"]
        assert len(sent_text) <= 4000


class TestFormatErrorMessage:
    def test_includes_exception_type_and_message(self) -> None:
        try:
            raise ValueError("something broke")
        except ValueError as exc:
            text = format_error_message(exc, user_id=123)
        assert "ValueError" in text
        assert "something broke" in text
        assert "123" in text

    def test_truncates_to_max_length(self) -> None:
        try:
            raise ValueError("x" * 5000)
        except ValueError as exc:
            text = format_error_message(exc, user_id=None)
        assert len(text) <= 4000

    def test_handles_none_user_id(self) -> None:
        try:
            raise ValueError("err")
        except ValueError as exc:
            text = format_error_message(exc, user_id=None)
        assert "None" in text
