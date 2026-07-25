"""fix-4 F2-62: a card edit REPORTS whether it landed.

`edit_card_caption` used to swallow a lost message at WARNING and return None,
so `_repaint_decided` could not tell success from loss — «молча пропустила», the
live 12:04 fact where the board twin wore the verdict and the topic twin stayed
on the old caption forever.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramNotFound
from aiogram.types import InlineKeyboardMarkup

from apps.doctor.features.board.card_ops import edit_card_caption

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_KB = InlineKeyboardMarkup(inline_keyboard=[])


async def test_edit_card_caption_returns_true_on_success() -> None:
    assert await edit_card_caption(AsyncMock(), -100, 999, "x", _KB) is True


async def test_edit_card_caption_returns_false_on_a_lost_message() -> None:
    sender = AsyncMock()
    sender.edit_message_caption.side_effect = TelegramNotFound(
        method=MagicMock(), message="message to edit not found"
    )
    assert await edit_card_caption(sender, -100, 999, "x", _KB) is False
