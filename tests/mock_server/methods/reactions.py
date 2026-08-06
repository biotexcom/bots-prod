"""Message reactions (T36) — `setMessageReaction`.

The two-rooms mirror puts the same reaction on the twin of every message
somebody reacts to, so the mock has to be able to serve the call or that arm can
only ever be tested against a hand-mock (`testing.md` Mock parity).

State lives on `ChatState.reactions`, keyed by (chat_id, message_id), so a test
reads back exactly what the bot put where. An EMPTY list is a REMOVAL, which is
what Telegram itself means by it — the key is dropped rather than left holding
an empty list, so «has no reactions» is one condition and not two.
"""

from __future__ import annotations

from typing import Any

from tests.mock_server.chat_state import ChatState


def handle_set_message_reaction(
    data: dict[str, Any], chat_state: ChatState
) -> dict[str, Any]:
    """Set (or clear) the reactions on one message."""
    chat_id = int(data["chat_id"])
    message_id = int(data["message_id"])
    emoji = [
        str(item.get("emoji", ""))
        for item in data.get("reaction") or []
        if item.get("type") == "emoji"
    ]
    if emoji:
        chat_state.reactions[(chat_id, message_id)] = emoji
    else:
        chat_state.reactions.pop((chat_id, message_id), None)
    return {"ok": True, "result": True}
