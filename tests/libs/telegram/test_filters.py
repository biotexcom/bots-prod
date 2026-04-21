"""Tests for TopicFilter."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from aiogram.types import Message, User

from libs.telegram.filters import TopicFilter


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
