"""Tests for TopicFilter + PrivateChatFilter."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, Chat, InaccessibleMessage, Message, User

from libs.telegram.filters import PrivateChatFilter, TopicFilter


def _message(thread_id: int | None, user_id: int = 42) -> Message:
    return Message.model_construct(
        message_id=1,
        date=0,
        chat=None,  # type: ignore[arg-type]
        from_user=User(id=user_id, is_bot=False, first_name="x"),
        message_thread_id=thread_id,
    )


@pytest.fixture
def reader() -> AsyncMock:
    return AsyncMock()


async def test_passes_when_thread_id_matches(reader: AsyncMock) -> None:
    reader.return_value = 7
    f = TopicFilter(reader=reader)
    assert await f(_message(thread_id=7)) is True


async def test_rejects_when_thread_id_differs(reader: AsyncMock) -> None:
    reader.return_value = 7
    f = TopicFilter(reader=reader)
    assert await f(_message(thread_id=99)) is False


async def test_rejects_when_no_thread_id_but_expected(reader: AsyncMock) -> None:
    reader.return_value = 7
    f = TopicFilter(reader=reader)
    assert await f(_message(thread_id=None)) is False


async def test_allows_pre_migration_when_reader_returns_none(
    reader: AsyncMock,
) -> None:
    reader.return_value = None
    f = TopicFilter(reader=reader)
    assert await f(_message(thread_id=None)) is True


async def test_rejects_event_without_from_user(reader: AsyncMock) -> None:
    f = TopicFilter(reader=reader)
    msg = Message.model_construct(
        message_id=1,
        date=0,
        chat=None,  # type: ignore[arg-type]
        from_user=None,
        message_thread_id=None,
    )
    assert await f(msg) is False


# --- PrivateChatFilter -------------------------------------------------------


def _private_chat_message(chat_type: ChatType) -> Message:
    return Message.model_construct(
        message_id=1,
        date=0,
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
