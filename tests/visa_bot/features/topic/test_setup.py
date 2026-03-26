"""Tests for visa topic feature setup."""

from aiogram import Dispatcher, Router

from visa_bot.features import auto_discover
from visa_bot.features.topic import setup


class TestSetup:
    def test_returns_router(self) -> None:
        assert isinstance(setup(), Router)

    def test_router_name(self) -> None:
        assert setup().name == "visa_topic"

    def test_has_message_middleware(self) -> None:
        # TopicAccessMiddleware + ContentFilterMiddleware = 2
        assert len(setup().message.outer_middleware) == 2

    def test_has_callback_middleware(self) -> None:
        # TopicAccessMiddleware only
        assert len(setup().callback_query.outer_middleware) == 1


class TestAutoDiscover:
    def test_finds_topic(self) -> None:
        routers = auto_discover()
        names = [r.name for r in routers]
        assert "visa_topic" in names


class TestMiddlewareIntegration:
    async def test_content_filter_blocks_text(self, visa_dp: Dispatcher) -> None:
        from tests.mock_server import MockTelegramBot
        from tests.visa_bot.features.topic.conftest import OWNER_TG_ID, visa_bot_kwargs

        async with MockTelegramBot(
            visa_dp, user_id=OWNER_TG_ID, **visa_bot_kwargs()
        ) as bot:
            await bot.send_message("random text")
            last = bot.get_last_bot_message()
            assert last is not None
            assert "кнопки" in last.text.lower()

    async def test_clear_works_through_middleware(self, visa_dp: Dispatcher) -> None:
        from tests.mock_server import MockTelegramBot
        from tests.visa_bot.features.topic.conftest import OWNER_TG_ID, visa_bot_kwargs
        from visa_bot.features.topic.callbacks import (
            VisaMenuAction,
            VisaTopicMenuCallback,
        )

        async with MockTelegramBot(
            visa_dp, user_id=OWNER_TG_ID, **visa_bot_kwargs()
        ) as bot:
            cb_data = VisaTopicMenuCallback(action=VisaMenuAction.CLEAR).pack()
            await bot.click_button(cb_data, message_id=1)
            answers = bot.get_callback_answers()
            assert len(answers) >= 1
