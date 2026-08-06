"""PyroTGFork smoke test (plan T16) — no network, no session, no login.

The userbot half of `tg_rooms` rests on exactly three raw MTProto shapes. This
test is the belt that says the pinned release still carries them: a yanked or
re-cut release that dropped one would otherwise only fail on a live box, at
bootstrap time, in front of the owner.
"""

from __future__ import annotations

import warnings

# The fork's generated raw layer ships docstrings with unescaped backslashes.
# They are cosmetic, they come from Telegram's own schema text, and they are not
# ours to fix — silenced at import so the suite's warning summary stays readable.
with warnings.catch_warnings():
    warnings.simplefilter("ignore", SyntaxWarning)
    from pyrogram import Client, raw


def test_the_client_is_constructible_without_touching_the_network() -> None:
    client = Client(
        "tg_rooms_smoke",
        api_id=1,
        api_hash="x",
        in_memory=True,
        no_updates=True,
    )
    # The fork leaves `is_connected` at None until `connect()` runs — "not
    # connected" is falsy here, never literally False. Constructing must not
    # dial out, must not write a session file, and must keep no_updates.
    assert not client.is_connected
    assert client.name == "tg_rooms_smoke"
    assert client.no_updates is True
    assert client.in_memory is True


def test_toggle_forum_exists_and_takes_channel_enabled_tabs() -> None:
    # The bootstrap's second step: turn a fresh supergroup into a forum.
    assert set(raw.functions.channels.ToggleForum.__slots__) == {
        "channel",
        "enabled",
        "tabs",
    }


def test_the_forum_pin_lives_on_messages_not_channels() -> None:
    # Plan T16 named `channels.UpdatePinnedForumTopic`; the fork puts it on
    # `messages`. This assertion is the record of which one is real.
    assert not hasattr(raw.functions.channels, "UpdatePinnedForumTopic")
    assert set(raw.functions.messages.UpdatePinnedForumTopic.__slots__) == {
        "peer",
        "topic_id",
        "pinned",
    }


def test_the_deletion_update_carries_the_channel_and_its_message_ids() -> None:
    # C5's contract: the deletion observer reads exactly these two fields.
    slots = set(raw.types.UpdateDeleteChannelMessages.__slots__)
    assert {"channel_id", "messages"} <= slots
