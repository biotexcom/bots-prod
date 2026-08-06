"""Mock-server feature test for `setMessageReaction` (T36/T39, testing.md parity).

The two-rooms mirror puts the same reaction on the twin of every message
somebody reacts to, so the mock has to serve the call or that arm can only ever
be tested against a hand-mock.
"""

from __future__ import annotations

import pytest

from tests.mock_server.chat_state import ChatState
from tests.mock_server.methods.reactions import handle_set_message_reaction
from tests.mock_server.updates import UpdateBuilder

_CHAT = -1_001_000_000_001
_MESSAGE = 900


@pytest.fixture
def state() -> ChatState:
    return ChatState()


def test_set_message_reaction_records_the_emoji_on_the_message(
    state: ChatState,
) -> None:
    answer = handle_set_message_reaction(
        {
            "chat_id": _CHAT,
            "message_id": _MESSAGE,
            "reaction": [{"type": "emoji", "emoji": "👍"}],
        },
        state,
    )

    assert answer == {"ok": True, "result": True}
    assert state.reactions[(_CHAT, _MESSAGE)] == ["👍"]


def test_an_empty_reaction_removes_it(state: ChatState) -> None:
    """A removal DROPS the key rather than storing an empty list, so «has no
    reactions» is one condition and not two."""
    state.reactions[(_CHAT, _MESSAGE)] = ["👍"]

    handle_set_message_reaction(
        {"chat_id": _CHAT, "message_id": _MESSAGE, "reaction": []}, state
    )

    assert (_CHAT, _MESSAGE) not in state.reactions


def test_a_custom_emoji_is_not_recorded_as_a_standard_one(state: ChatState) -> None:
    """Only what a bot can actually set lands in the state — a custom emoji in
    the payload must not read back as if the bot had put it there."""
    handle_set_message_reaction(
        {
            "chat_id": _CHAT,
            "message_id": _MESSAGE,
            "reaction": [
                {"type": "emoji", "emoji": "👍"},
                {"type": "custom_emoji", "custom_emoji_id": "5379"},
            ],
        },
        state,
    )

    assert state.reactions[(_CHAT, _MESSAGE)] == ["👍"]


def test_the_builder_makes_a_reaction_update_the_dispatcher_can_route() -> None:
    update = UpdateBuilder(chat_id=_CHAT, chat_type="supergroup")

    reacted = update.make_message_reaction_update(_MESSAGE, ["👍"])
    removed = update.make_message_reaction_update(_MESSAGE, [], old=["👍"])

    assert reacted.message_reaction is not None
    assert [r.emoji for r in reacted.message_reaction.new_reaction] == ["👍"]  # type: ignore[union-attr]
    assert removed.message_reaction is not None
    assert removed.message_reaction.new_reaction == []
    assert [r.emoji for r in removed.message_reaction.old_reaction] == ["👍"]  # type: ignore[union-attr]


def test_the_builder_makes_an_edited_message_update() -> None:
    update = UpdateBuilder(chat_id=_CHAT, chat_type="supergroup")

    edited = update.make_edited_message_update("Xayrli kun", message_id=_MESSAGE)

    assert edited.edited_message is not None
    # The id is the CALLER's — an edit that invented a fresh one would be a
    # different message.
    assert edited.edited_message.message_id == _MESSAGE
    assert edited.edited_message.text == "Xayrli kun"


def test_the_builder_makes_a_join_request_update() -> None:
    update = UpdateBuilder(chat_id=_CHAT, chat_type="supergroup", user_id=777)

    request = update.make_chat_join_request_update()

    assert request.chat_join_request is not None
    assert request.chat_join_request.chat.id == _CHAT
    assert request.chat_join_request.from_user.id == 777
