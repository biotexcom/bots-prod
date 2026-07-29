"""The shared ✅-press toast (fix-2 ledger 7) — one press, one answer."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from aiogram.exceptions import TelegramBadRequest
from aiogram.utils.callback_answer import CallbackAnswer

from libs.flows.press_toast import flash_press_toast
from libs.templates.flows import FlowPrompts


def _answer() -> CallbackAnswer:
    return CallbackAnswer(answered=False)


async def test_the_brains_toast_is_what_the_presser_sees() -> None:
    cb = MagicMock()
    cb.answer = AsyncMock()
    answer = _answer()
    await flash_press_toast(cb, answer, {"confirm_toast": "Отправляю"})
    cb.answer.assert_awaited_once_with(text="Отправляю")


async def test_a_missing_toast_falls_back_to_brain_doing() -> None:
    cb = MagicMock()
    cb.answer = AsyncMock()
    await flash_press_toast(cb, _answer(), {})
    cb.answer.assert_awaited_once_with(text=FlowPrompts.brain_doing())


async def test_the_deferred_middleware_answer_is_disabled() -> None:
    """I4: without `disable()` the middleware's unwrapped `finally` answers a
    SECOND time and raises out of the middleware."""
    cb = MagicMock()
    cb.answer = AsyncMock()
    answer = _answer()
    await flash_press_toast(cb, answer, {"confirm_toast": "x"})
    assert answer.disabled is True


async def test_a_spent_query_never_kills_the_press() -> None:
    """An expired callback query is routine and non-actionable — the press
    still commits (the suppress is scoped to the answer alone)."""
    cb = MagicMock()
    cb.answer = AsyncMock(
        side_effect=TelegramBadRequest(method=MagicMock(), message="old")
    )
    answer = _answer()
    await flash_press_toast(cb, answer, {"confirm_toast": "x"})
    assert answer.disabled is True
