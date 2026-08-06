"""The socket wire format (plan T17 test 1)."""

from __future__ import annotations

import pytest

from tooling.mcp.tg_rooms.daemon.protocol import (
    COMMAND_NAMES,
    Command,
    ProtocolError,
    Reply,
    decode_command,
    decode_reply,
)


def test_a_command_round_trips() -> None:
    original = Command(name="rename_room", args={"chat_id": -100123, "title": "Lab"})
    assert decode_command(original.encode()) == original


def test_a_reply_round_trips_in_both_shapes() -> None:
    ok = Reply.success({"chat_id": -100123})
    bad = Reply.failure("ChannelPrivate: no access")
    assert decode_reply(ok.encode()) == ok
    assert decode_reply(bad.encode()) == bad


def test_an_unknown_command_name_is_refused_by_name() -> None:
    with pytest.raises(ProtocolError, match="unknown command: drop_database"):
        decode_command('{"name": "drop_database", "args": {}}')


def test_a_line_that_is_not_json_is_refused() -> None:
    with pytest.raises(ProtocolError, match="not JSON"):
        decode_command("{oops")


def test_a_nameless_line_is_refused() -> None:
    with pytest.raises(ProtocolError, match="missing command name"):
        decode_command('{"args": {}}')


def test_non_object_args_are_refused() -> None:
    with pytest.raises(ProtocolError, match="args must be an object"):
        decode_command('{"name": "ping", "args": [1, 2]}')


def test_args_default_to_empty() -> None:
    assert decode_command('{"name": "ping"}').args == {}


def test_the_command_names_are_the_eight_the_daemon_serves() -> None:
    assert set(COMMAND_NAMES) == {
        "create_room_pair",
        "set_permissions",
        "promote_bot",
        "pin_general",
        "rename_room",
        "set_room_photo",
        "list_members",
        "ping",
    }
