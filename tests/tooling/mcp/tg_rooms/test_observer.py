"""The deletion observer (plan T17 test 3, clarify-log C5)."""

from __future__ import annotations

from tests.tooling.mcp.tg_rooms.fakes import SpyDeleter, StubFeed
from tooling.mcp.tg_rooms.daemon.observer import TwinRef, bot_chat_id, mirror_deletion

_CHANNEL_ID = 4_349_282_840
_GROUP_ID = -1_004_349_282_840
_TWIN_GROUP_ID = -1_004_395_148_425
_ROOM_ID = 7


def _feed() -> StubFeed:
    return StubFeed(
        room_for_group={_GROUP_ID: _ROOM_ID},
        twins={(_ROOM_ID, 500): TwinRef(group_id=_TWIN_GROUP_ID, message_id=901)},
    )


def test_an_mtproto_channel_id_becomes_its_bot_api_chat_id() -> None:
    assert bot_chat_id(_CHANNEL_ID) == _GROUP_ID


async def test_a_deleted_line_is_marked_and_its_twin_removed_once() -> None:
    feed, deleter = _feed(), SpyDeleter()
    deleted = await mirror_deletion(
        channel_id=_CHANNEL_ID, message_ids=(500,), feed=feed, deleter=deleter
    )
    assert deleted == 1
    assert feed.marked == [(_ROOM_ID, 500)]
    assert deleter.deleted == [(_TWIN_GROUP_ID, 901)]


async def test_a_message_the_feed_never_saw_is_a_quiet_no_op() -> None:
    feed, deleter = _feed(), SpyDeleter()
    deleted = await mirror_deletion(
        channel_id=_CHANNEL_ID, message_ids=(4242,), feed=feed, deleter=deleter
    )
    assert deleted == 0
    assert feed.marked == []
    assert deleter.deleted == []


async def test_a_deletion_in_an_unknown_room_touches_nothing() -> None:
    feed, deleter = StubFeed(), SpyDeleter()
    deleted = await mirror_deletion(
        channel_id=_CHANNEL_ID, message_ids=(500,), feed=feed, deleter=deleter
    )
    assert deleted == 0
    assert feed.marked == [] and deleter.deleted == []


async def test_a_batch_deletion_mirrors_every_known_id_and_skips_the_rest() -> None:
    feed = StubFeed(
        room_for_group={_GROUP_ID: _ROOM_ID},
        twins={
            (_ROOM_ID, 500): TwinRef(group_id=_TWIN_GROUP_ID, message_id=901),
            (_ROOM_ID, 501): TwinRef(group_id=_TWIN_GROUP_ID, message_id=902),
        },
    )
    deleter = SpyDeleter()
    deleted = await mirror_deletion(
        channel_id=_CHANNEL_ID,
        message_ids=(500, 4242, 501),
        feed=feed,
        deleter=deleter,
    )
    assert deleted == 2
    assert deleter.deleted == [(_TWIN_GROUP_ID, 901), (_TWIN_GROUP_ID, 902)]


async def test_a_known_line_with_no_twin_is_marked_but_deletes_nothing() -> None:
    # A line posted before its room had a mirror: it IS ours, it has no twin.
    feed = StubFeed(
        room_for_group={_GROUP_ID: _ROOM_ID}, twins={}, known={(_ROOM_ID, 7)}
    )
    deleter = SpyDeleter()
    deleted = await mirror_deletion(
        channel_id=_CHANNEL_ID, message_ids=(7,), feed=feed, deleter=deleter
    )
    assert deleted == 0
    assert feed.marked == [(_ROOM_ID, 7)]
    assert deleter.deleted == []
