"""Tests for get_global_middleware()."""

from libs.middleware import get_global_middleware
from libs.middleware.dispatcher.error_handler import TelegramErrorMiddleware
from libs.middleware.dispatcher.lang import LangMiddleware
from libs.middleware.dispatcher.logging_context import LoggingContextMiddleware


class TestGetGlobalMiddleware:
    def test_returns_list(self) -> None:
        mws = get_global_middleware()
        assert isinstance(mws, list)
        assert len(mws) == 3

    def test_error_handler_first(self) -> None:
        mws = get_global_middleware()
        assert isinstance(mws[0], TelegramErrorMiddleware)

    def test_logging_context_second(self) -> None:
        mws = get_global_middleware()
        assert isinstance(mws[1], LoggingContextMiddleware)

    def test_lang_third(self) -> None:
        mws = get_global_middleware()
        assert isinstance(mws[2], LangMiddleware)

    def test_returns_fresh_instances(self) -> None:
        first = get_global_middleware()
        second = get_global_middleware()
        for m1, m2 in zip(first, second, strict=True):
            assert m1 is not m2

    def test_all_are_base_middleware(self) -> None:
        from aiogram import BaseMiddleware

        mws = get_global_middleware()
        for mw in mws:
            assert isinstance(mw, BaseMiddleware)
