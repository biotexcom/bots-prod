"""Room membership methods — join requests, invite links, member tags (T29).

The bot decides who gets into a lab's rooms, so these three are on the request
path of a real feature: the E2E harness has to be able to serve them or the
join flow can only ever be tested against a hand-mock.

State lives in `ChatState.membership` so a test can read back what the bot did —
who was approved, who was declined, and what tag each approved person carries.
"""

from __future__ import annotations

from typing import Any

from tests.mock_server.chat_state import ChatState


def handle_approve_chat_join_request(
    data: dict[str, Any], chat_state: ChatState
) -> dict[str, Any]:
    """Let somebody in. Records the pair so a test can assert on it."""
    chat_id = int(data["chat_id"])
    user_id = int(data["user_id"])
    chat_state.membership.approved.append((chat_id, user_id))
    chat_state.membership.pending.discard((chat_id, user_id))
    return {"ok": True, "result": True}


def handle_decline_chat_join_request(
    data: dict[str, Any], chat_state: ChatState
) -> dict[str, Any]:
    """Refuse somebody. Recorded the same way as an approval."""
    chat_id = int(data["chat_id"])
    user_id = int(data["user_id"])
    chat_state.membership.declined.append((chat_id, user_id))
    chat_state.membership.pending.discard((chat_id, user_id))
    return {"ok": True, "result": True}


def handle_set_chat_member_tag(
    data: dict[str, Any], chat_state: ChatState
) -> dict[str, Any]:
    """Stamp (or clear) the little word beside a name."""
    chat_id = int(data["chat_id"])
    user_id = int(data["user_id"])
    tag = data.get("tag")
    if tag is None:
        chat_state.membership.tags.pop((chat_id, user_id), None)
    else:
        chat_state.membership.tags[(chat_id, user_id)] = str(tag)
    return {"ok": True, "result": True}


def handle_create_chat_invite_link(
    data: dict[str, Any], chat_state: ChatState
) -> dict[str, Any]:
    """Mint a link. The real API refuses `member_limit` beside
    `creates_join_request`, and so does this — a room's whole gate is that every
    arrival becomes a request, and a test must not pass where Telegram fails."""
    chat_id = int(data["chat_id"])
    creates_join_request = bool(data.get("creates_join_request", False))
    if creates_join_request and data.get("member_limit") is not None:
        return {
            "ok": False,
            "error_code": 400,
            "description": (
                "Bad Request: member_limit can't be used with creates_join_request"
            ),
        }
    index = len(chat_state.membership.invite_links) + 1
    link = f"https://t.me/+mock{abs(chat_id)}_{index}"
    chat_state.membership.invite_links[link] = chat_id
    return {
        "ok": True,
        "result": {
            "invite_link": link,
            "creator": {"id": 1, "is_bot": True, "first_name": "bot"},
            "creates_join_request": creates_join_request,
            "is_primary": False,
            "is_revoked": False,
            "name": data.get("name"),
        },
    }
