"""Tests for PrivateChatFilter."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, Chat, InaccessibleMessage, Message, User

from libs.telegram.filters import PrivateChatFilter


def _private_chat_message(chat_type: ChatType) -> Message:
    return Message.model_construct(
        message_id=1,
        date=datetime(2026, 1, 1, tzinfo=UTC),
        chat=Chat(id=1, type=chat_type),
        from_user=User(id=7, is_bot=False, first_name="U"),
    )


def _private_chat_callback(chat_type: ChatType | None) -> CallbackQuery:
    if chat_type is None:
        inaccessible = InaccessibleMessage.model_construct(
            chat=Chat(id=1, type=ChatType.PRIVATE),
            message_id=1,
        )
        return CallbackQuery.model_construct(
            id="x",
            from_user=User(id=7, is_bot=False, first_name="U"),
            chat_instance="ci",
            message=inaccessible,
            data="d",
        )
    msg = _private_chat_message(chat_type)
    return CallbackQuery.model_construct(
        id="x",
        from_user=User(id=7, is_bot=False, first_name="U"),
        chat_instance="ci",
        message=msg,
        data="d",
    )


@pytest.mark.parametrize(
    ("chat_type", "expected"),
    [
        (ChatType.PRIVATE, True),
        (ChatType.GROUP, False),
        (ChatType.SUPERGROUP, False),
        (ChatType.CHANNEL, False),
    ],
)
async def test_private_chat_filter_message(
    chat_type: ChatType,
    expected: bool,
) -> None:
    f = PrivateChatFilter()
    assert await f(_private_chat_message(chat_type)) is expected


@pytest.mark.parametrize(
    ("chat_type", "expected"),
    [
        (ChatType.PRIVATE, True),
        (ChatType.GROUP, False),
        (ChatType.SUPERGROUP, False),
    ],
)
async def test_private_chat_filter_callback(
    chat_type: ChatType,
    expected: bool,
) -> None:
    f = PrivateChatFilter()
    assert await f(_private_chat_callback(chat_type)) is expected


async def test_private_chat_filter_callback_inaccessible_message_rejects() -> None:
    f = PrivateChatFilter()
    assert await f(_private_chat_callback(None)) is False


async def test_private_chat_filter_callback_no_message_rejects() -> None:
    f = PrivateChatFilter()
    cb = CallbackQuery.model_construct(
        id="x",
        from_user=User(id=7, is_bot=False, first_name="U"),
        chat_instance="ci",
        message=None,
        data="d",
    )
    assert await f(cb) is False
