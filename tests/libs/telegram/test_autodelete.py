"""Unit tests for libs.telegram.autodelete.reply_and_autodelete."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramForbiddenError

import libs.telegram.autodelete as autodelete_mod
from libs.telegram.autodelete import reply_and_autodelete


def _make_message(
    *, text_msg_id: int = 10, reply_msg_id: int = 11, chat_id: int = 123
) -> MagicMock:
    message = MagicMock()
    message.message_id = text_msg_id
    message.chat.id = chat_id
    message.bot = MagicMock()
    reply = MagicMock()
    reply.message_id = reply_msg_id
    message.answer = AsyncMock(return_value=reply)
    return message


async def test_replies_and_schedules_delete_of_both_ids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_schedule_delete(
        bot: object, chat_id: int, message_ids: list[int], delay: float = 3.0
    ) -> None:
        captured.update(bot=bot, chat_id=chat_id, message_ids=message_ids, delay=delay)

    monkeypatch.setattr(autodelete_mod, "schedule_delete", fake_schedule_delete)
    message = _make_message()

    await reply_and_autodelete(message, "wrong value", delay=2.0)

    message.answer.assert_awaited_once_with("wrong value")
    assert captured["message_ids"] == [10, 11]
    assert captured["chat_id"] == 123
    assert captured["delay"] == 2.0
    assert captured["bot"] is message.bot


async def test_bot_blocked_suppresses_and_does_not_schedule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scheduled = False

    def fake_schedule_delete(*_args: object, **_kwargs: object) -> None:
        nonlocal scheduled
        scheduled = True

    monkeypatch.setattr(autodelete_mod, "schedule_delete", fake_schedule_delete)
    message = _make_message()
    message.answer = AsyncMock(
        side_effect=TelegramForbiddenError(
            method=MagicMock(), message="bot was blocked"
        ),
    )

    await reply_and_autodelete(message, "wrong value")  # must NOT raise

    assert scheduled is False
