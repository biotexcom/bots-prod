"""Mock parity for sendMediaGroup (ф4 T10) — a documents album 2–10 items.

The doctor delivery posts а documents album through GroupSender.send_media_group;
the mock must serve it (one Message per item, a shared media_group_id) and reject
a <2-item album the same way the real Bot API does.
"""

from __future__ import annotations

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InputMediaDocument

from tests.mock_server import MockBot

GROUP_CHAT_ID = -1001234567890


async def test_documents_album_returns_message_per_item() -> None:
    async with MockBot() as mock:
        msgs = await mock.bot.send_media_group(
            chat_id=GROUP_CHAT_ID,
            media=[
                InputMediaDocument(media="doc-1", caption="pack", parse_mode="HTML"),
                InputMediaDocument(media="doc-2"),
            ],
        )
        assert len(msgs) == 2
        assert msgs[0].media_group_id == msgs[1].media_group_id


async def test_one_item_album_is_rejected() -> None:
    async with MockBot() as mock:
        with pytest.raises(TelegramBadRequest):
            await mock.bot.send_media_group(
                chat_id=GROUP_CHAT_ID,
                media=[InputMediaDocument(media="only-one")],
            )
