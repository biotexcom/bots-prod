"""Tests for get_global_middleware()."""

from call_bot.middleware import get_global_middleware
from call_bot.middleware.error_handler import TelegramErrorMiddleware
from call_bot.middleware.logging_context import LoggingContextMiddleware


class TestGetGlobalMiddleware:
    def test_returns_list(self) -> None:
        mws = get_global_middleware()
        assert isinstance(mws, list)
        assert len(mws) == 2

    def test_error_handler_first(self) -> None:
        mws = get_global_middleware()
        assert isinstance(mws[0], TelegramErrorMiddleware)

    def test_logging_context_second(self) -> None:
        mws = get_global_middleware()
        assert isinstance(mws[1], LoggingContextMiddleware)
