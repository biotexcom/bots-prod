"""Bot API 10.2 rich messages (aiogram 3.30) — `sendRichMessage`.

A rich message carries no `text`: its words live inside a BLOCK tree
(`InputRichMessage.blocks`), which is why the checklist card and the identity
confrontation can express collapsed groups, native checkboxes and an inline
photo at all. The mock stores the payload it was sent so a test can assert on
the exact tree the production builder produced.

The `editMessageText` half lives with the other edits in `messages.py` — Bot API
10.2 added `rich_message` to the EXISTING method rather than a new one, and
splitting it here would hide that from anyone reading the edit path.
"""

from __future__ import annotations

import logging
from typing import Any

from tests.mock_server.chat_state import ChatState
from tests.mock_server.responses import (
    make_error_response,
    make_message_response,
    make_ok_response,
)

logger = logging.getLogger(__name__)

_BOT_USER_ID = 1234567890


def _safe_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def handle_send_rich_message(
    data: dict[str, Any],
    chat_state: ChatState,
) -> dict[str, Any]:
    """Handle sendRichMessage — store the block tree, answer with a Message."""
    chat_id = _safe_int(data.get("chat_id"))
    rich_message = data.get("rich_message")

    if chat_id is None:
        return make_error_response("Bad Request: chat_id is required")
    if not isinstance(rich_message, dict):
        return make_error_response("Bad Request: rich_message is required")

    reply_markup = data.get("reply_markup")
    reply_parameters = data.get("reply_parameters")
    reply_to = (
        _safe_int(reply_parameters.get("message_id"))
        if isinstance(reply_parameters, dict)
        else None
    )
    stored = chat_state.add_message(
        chat_id=chat_id,
        from_user_id=_BOT_USER_ID,
        is_bot=True,
        reply_markup=reply_markup,
        message_thread_id=_safe_int(data.get("message_thread_id")),
        reply_to_message=reply_to,
        rich_message=rich_message,
    )

    logger.debug(
        "sendRichMessage: chat=%d, message=%d, blocks=%d",
        chat_id,
        stored.message_id,
        len(rich_message.get("blocks") or []),
    )

    return make_ok_response(
        make_message_response(
            message_id=stored.message_id,
            chat_id=chat_id,
            reply_markup=reply_markup,
            message_thread_id=stored.message_thread_id,
        )
    )
