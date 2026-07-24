"""fix-1 T18 (F2-04): a GROUP update binds its chat + topic into the log context.

The live acceptance campaign had to getUpdates-fish for chat ids to work out
WHICH group an incident belonged to. Every group event now carries `chat_id` +
`message_thread_id`, so one filter reconstructs a room's history. DM updates
bind nothing new — their log lines stay byte-identical.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import structlog
from aiogram.types import Update

from libs.middleware.dispatcher.logging_context import LoggingContextMiddleware


def _chat(chat_id: int, chat_type: str) -> MagicMock:
    chat = MagicMock()
    chat.id = chat_id
    chat.type = chat_type
    return chat


def _update() -> MagicMock:
    update = MagicMock(spec=Update)
    update.event_type = "message"
    return update


async def test_group_update_binds_chat_and_thread() -> None:
    """F2-04: a group incident must be greppable by its group."""
    mw = LoggingContextMiddleware()
    seen: dict[str, object] = {}

    async def handler(event: object, data: dict[str, object]) -> None:
        seen.update(structlog.contextvars.get_contextvars())

    await mw(
        handler,
        _update(),
        {
            "event_from_user": None,
            "event_chat": _chat(-100123, "supergroup"),
            "event_thread_id": 42,
        },
    )

    assert seen["chat_id"] == -100123
    assert seen["message_thread_id"] == 42


async def test_group_update_outside_a_topic_binds_none_thread() -> None:
    mw = LoggingContextMiddleware()
    seen: dict[str, object] = {}

    async def handler(event: object, data: dict[str, object]) -> None:
        seen.update(structlog.contextvars.get_contextvars())

    await mw(
        handler,
        _update(),
        {"event_from_user": None, "event_chat": _chat(-100123, "supergroup")},
    )

    assert seen["chat_id"] == -100123
    assert seen["message_thread_id"] is None


async def test_private_update_binds_no_chat_keys() -> None:
    mw = LoggingContextMiddleware()
    seen: dict[str, object] = {}

    async def handler(event: object, data: dict[str, object]) -> None:
        seen.update(structlog.contextvars.get_contextvars())

    await mw(
        handler,
        _update(),
        {"event_from_user": None, "event_chat": _chat(555, "private")},
    )

    assert "chat_id" not in seen
    assert "message_thread_id" not in seen
