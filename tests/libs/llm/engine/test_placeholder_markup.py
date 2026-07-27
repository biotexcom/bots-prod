"""fix-5 F2-44: the thinking placeholder can keep a way OUT on screen.

(The wiring — that the brain dialog actually asks for it — is pinned in
`tests/libs/flows/test_brain_dialog.py`; this module covers the mechanism.)

The brain dialog strips every earlier keyboard before it thinks (strip-then-think),
so without a keyboard on the placeholder itself the manager is locked in for the
whole model turn. `_open_placeholder` forwards an optional markup; a GROUP still
gets no placeholder at all (F2-47).
"""

from __future__ import annotations

from unittest.mock import AsyncMock

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.llm.engine.claude_runner import _open_placeholder

_KB = InlineKeyboardMarkup(
    inline_keyboard=[[InlineKeyboardButton(text="◀ Назад", callback_data="fls:cancel")]]
)


async def test_placeholder_carries_the_markup_it_is_given() -> None:
    bot = AsyncMock()
    await _open_placeholder(bot, 777, None, _KB)
    assert bot.send_message.await_args.kwargs["reply_markup"] is _KB


async def test_placeholder_without_a_markup_is_unchanged() -> None:
    """Every other surface (lab, doctor, qa, the CLI normalizer) passes nothing."""
    bot = AsyncMock()
    await _open_placeholder(bot, 777, None)
    assert bot.send_message.await_args.kwargs["reply_markup"] is None


async def test_a_group_still_thinks_silently() -> None:
    bot = AsyncMock()
    placeholder, error = await _open_placeholder(bot, -100500, 12, _KB)
    assert placeholder is None
    assert error is None
    bot.send_message.assert_not_awaited()
