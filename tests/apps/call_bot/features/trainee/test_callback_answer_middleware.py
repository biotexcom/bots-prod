"""Tests for CallbackAnswerMiddleware registration in create_dp()."""

from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.callback_answer import CallbackAnswerMiddleware

from libs.middleware.dispatcher.throttle import ThrottleMiddleware
from main import create_dp


class TestCallbackAnswerMiddleware:
    """CallbackAnswerMiddleware is registered correctly in create_dp()."""

    def test_callback_answer_middleware_registered(self) -> None:
        """CallbackAnswerMiddleware is in dp.callback_query middleware chain."""
        storage = MemoryStorage()
        dp = create_dp(storage)

        mw_types = [type(mw) for mw in dp.callback_query.middleware]
        assert CallbackAnswerMiddleware in mw_types

    def test_callback_answer_middleware_before_throttle(self) -> None:
        """CallbackAnswerMiddleware runs before ThrottleMiddleware.

        Order: CallbackAnswer first (answer instantly) → Throttle (block dupes).
        """
        storage = MemoryStorage()
        dp = create_dp(storage)

        mw_types = [type(mw) for mw in dp.callback_query.middleware]
        ca_idx = mw_types.index(CallbackAnswerMiddleware)
        th_idx = mw_types.index(ThrottleMiddleware)  # type: ignore[arg-type]
        assert ca_idx < th_idx
