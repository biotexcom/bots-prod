"""Mock-server feature test for the room-membership methods (T29, testing.md parity)."""

from __future__ import annotations

import pytest

from tests.mock_server.chat_state import ChatState
from tests.mock_server.methods.membership import (
    handle_approve_chat_join_request,
    handle_create_chat_invite_link,
    handle_decline_chat_join_request,
    handle_set_chat_member_tag,
)

_CHAT = -1_001_000_000_001
_USER = 8_542_208_463


@pytest.fixture
def state() -> ChatState:
    return ChatState()


def test_an_approval_is_recorded(state: ChatState) -> None:
    answer = handle_approve_chat_join_request(
        {"chat_id": _CHAT, "user_id": _USER}, state
    )
    assert answer == {"ok": True, "result": True}
    assert state.membership.approved == [(_CHAT, _USER)]
    assert state.membership.declined == []


def test_a_decline_is_recorded(state: ChatState) -> None:
    handle_decline_chat_join_request({"chat_id": _CHAT, "user_id": _USER}, state)
    assert state.membership.declined == [(_CHAT, _USER)]
    assert state.membership.approved == []


def test_a_tag_is_stored_per_chat_and_user(state: ChatState) -> None:
    handle_set_chat_member_tag(
        {"chat_id": _CHAT, "user_id": _USER, "tag": "laborant"}, state
    )
    assert state.membership.tags[(_CHAT, _USER)] == "laborant"


def test_the_same_person_carries_a_different_tag_per_room(state: ChatState) -> None:
    handle_set_chat_member_tag(
        {"chat_id": _CHAT, "user_id": _USER, "tag": "shifokor"}, state
    )
    handle_set_chat_member_tag(
        {"chat_id": -1_001_000_000_002, "user_id": _USER, "tag": "врач"}, state
    )
    assert state.membership.tags[(_CHAT, _USER)] == "shifokor"
    assert state.membership.tags[(-1_001_000_000_002, _USER)] == "врач"


def test_a_null_tag_clears_it(state: ChatState) -> None:
    handle_set_chat_member_tag({"chat_id": _CHAT, "user_id": _USER, "tag": "x"}, state)
    handle_set_chat_member_tag({"chat_id": _CHAT, "user_id": _USER}, state)
    assert (_CHAT, _USER) not in state.membership.tags


def test_an_invite_link_is_minted_and_remembered(state: ChatState) -> None:
    answer = handle_create_chat_invite_link(
        {"chat_id": _CHAT, "creates_join_request": True}, state
    )
    assert answer["ok"] is True
    link = answer["result"]["invite_link"]
    assert answer["result"]["creates_join_request"] is True
    assert state.membership.invite_links[link] == _CHAT


def test_member_limit_beside_join_requests_is_refused_like_telegram(
    state: ChatState,
) -> None:
    # The real API 400s on this pair. A mock that accepted it would let a test
    # pass on a call production could never make — and the join REQUEST is the
    # room's whole gate.
    answer = handle_create_chat_invite_link(
        {"chat_id": _CHAT, "creates_join_request": True, "member_limit": 5}, state
    )
    assert answer["ok"] is False
    assert answer["error_code"] == 400
    assert "member_limit" in answer["description"]


def test_a_plain_link_without_join_requests_still_works(state: ChatState) -> None:
    answer = handle_create_chat_invite_link(
        {"chat_id": _CHAT, "member_limit": 5}, state
    )
    assert answer["ok"] is True
    assert answer["result"]["creates_join_request"] is False


def test_every_link_is_unique(state: ChatState) -> None:
    first = handle_create_chat_invite_link({"chat_id": _CHAT}, state)
    second = handle_create_chat_invite_link({"chat_id": _CHAT}, state)
    assert first["result"]["invite_link"] != second["result"]["invite_link"]
