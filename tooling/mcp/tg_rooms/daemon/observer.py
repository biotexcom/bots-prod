"""The deletion observer (clarify-log C5).

A bot cannot see a human delete a message; the userbot can. When a line vanishes
from one room, its twin must vanish from the other, or the two rooms stop being
copies of one conversation.

The raw update is the contract, not the high-level handler: pyrotgfork's
`on_deleted_messages` shape for supergroups is unverified, while
`raw.types.UpdateDeleteChannelMessages(channel_id, messages, ...)` is a documented
field set the smoke test pins at the installed version.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import structlog

logger = structlog.get_logger(__name__)

# MTProto reports a bare channel id; Bot API chats are that id under the -100 prefix.
_SUPERGROUP_PREFIX = -1_000_000_000_000


def bot_chat_id(channel_id: int) -> int:
    """The Bot-API chat id for an MTProto channel id."""
    return _SUPERGROUP_PREFIX - channel_id


@dataclass(frozen=True, slots=True)
class TwinRef:
    """Where a mirrored copy lives: its chat and its message id."""

    group_id: int
    message_id: int


class DeletionFeed(Protocol):
    """The slice of the room feed a deletion needs (T22 supplies the real one)."""

    async def room_id_for_group(self, group_id: int) -> int | None: ...
    async def mark_deleted(self, room_id: int, message_id: int) -> bool: ...
    async def twin_ref(self, room_id: int, message_id: int) -> TwinRef | None: ...


class TwinDeleter(Protocol):
    """Deletes the twin. The userbot does it — it holds the creator rights."""

    async def delete_message(self, group_id: int, message_id: int) -> None: ...


async def mirror_deletion(
    *,
    channel_id: int,
    message_ids: tuple[int, ...],
    feed: DeletionFeed,
    deleter: TwinDeleter,
) -> int:
    """Mark each deleted id in the feed and delete its twin. Returns twins deleted.

    A message the feed does not know is NOT an error — a room holds plenty of
    lines that were never mirrored (a service plaque, anything posted before the
    room joined the feed), and deleting one of those must be a quiet no-op.
    """
    group_id = bot_chat_id(channel_id)
    await logger.ainfo(
        "room_deletion_mirror_started", group_id=group_id, count=len(message_ids)
    )
    room_id = await feed.room_id_for_group(group_id)
    if room_id is None:
        await logger.adebug("room_deletion_unknown_room", group_id=group_id)
        await logger.ainfo(
            "room_deletion_mirror_completed", group_id=group_id, deleted=0
        )
        return 0

    deleted = 0
    for message_id in message_ids:
        twin = await feed.twin_ref(room_id, message_id)
        known = await feed.mark_deleted(room_id, message_id)
        if not known:
            await logger.adebug(
                "room_deletion_unknown_message",
                group_id=group_id,
                message_id=message_id,
            )
            continue
        if twin is None:
            continue
        await deleter.delete_message(twin.group_id, twin.message_id)
        deleted += 1
    await logger.ainfo(
        "room_deletion_mirror_completed", group_id=group_id, deleted=deleted
    )
    return deleted
