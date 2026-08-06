"""The concrete `UserbotPort` — real MTProto, real account.

Everything a BOT is not allowed to do lives here: creating a supergroup, turning
it into a forum, promoting the bot, pinning General. Nothing else in the tree
imports pyrogram.

The permission POLICY is not restated here. It is read field-by-field off
`libs.telegram.room_permissions`, so the drift-locked aiogram constants stay the
one source of truth and this module is only a translation layer between two
libraries that happen to name the same switches identically.
"""

from __future__ import annotations

import contextlib
import warnings
from collections.abc import Awaitable, Callable
from typing import Final

import structlog

from libs.telegram.room_permissions import (
    ROOM_BOT_ADMIN_RIGHTS,
    ROOM_MEMBER_PERMISSIONS,
    USE_INDEPENDENT_CHAT_PERMISSIONS,
)
from tooling.mcp.tg_rooms.daemon.commands import FloodWaitError
from tooling.mcp.tg_rooms.daemon.config import DaemonConfig

with warnings.catch_warnings():  # the fork's generated docstrings, see the smoke test
    warnings.simplefilter("ignore", SyntaxWarning)
    from pyrogram import Client, raw
    from pyrogram import errors as pyro_errors
    from pyrogram import types as pyro_types

logger = structlog.get_logger(__name__)

# General is topic 1 in every forum — Telegram's own constant, not ours.
GENERAL_TOPIC_ID: Final[int] = 1


# Media kinds whose umbrella is the legacy `can_send_media_messages` switch.
_MEDIA_KINDS: Final[tuple[str, ...]] = (
    "can_send_audios",
    "can_send_documents",
    "can_send_photos",
    "can_send_videos",
    "can_send_video_notes",
    "can_send_voice_notes",
)


def _member_permissions() -> pyro_types.ChatPermissions:
    """Translate the drift-locked member set into pyrogram's model, by name.

    One field cannot be translated by name, and it decides whether a room can
    carry files at all. pyrogram writes MTProto's LEGACY umbrella
    `send_media = not can_send_media_messages`; aiogram dropped that field when
    Bot API split media into six kinds, so it is absent from our constant and
    arrives as None — which pyrogram reads as «ban all media», overriding the six
    granular flags it sends alongside. Probed live 2026-08-06 (T20): six switches
    sent True read back False until this line existed.

    So the umbrella is DERIVED: on when any media kind is on. There is still one
    source of truth — the drift-locked constant — and this is its adapter.
    """
    fields = {
        name: getattr(ROOM_MEMBER_PERMISSIONS, name)
        for name in ROOM_MEMBER_PERMISSIONS.model_fields_set
    }
    fields["can_send_media_messages"] = any(
        getattr(ROOM_MEMBER_PERMISSIONS, kind) for kind in _MEDIA_KINDS
    )
    return pyro_types.ChatPermissions(**fields)


def _bot_privileges() -> pyro_types.ChatPrivileges:
    """Translate the drift-locked admin rights into pyrogram's model, by name."""
    fields = {
        name: getattr(ROOM_BOT_ADMIN_RIGHTS, name)
        for name in ROOM_BOT_ADMIN_RIGHTS.model_fields_set
    }
    return pyro_types.ChatPrivileges(**fields)


class PyrogramUserbot:
    """`UserbotPort` over one live MTProto client."""

    __slots__ = ("_client",)

    def __init__(self, config: DaemonConfig) -> None:
        self._client = Client(
            config.session_name,
            api_id=config.api_id,
            api_hash=config.api_hash,
            workdir=str(config.session_dir),
            no_updates=False,
        )

    async def start(self) -> None:
        """Connect the account. Raises if the stored authorisation is gone."""
        await self._client.start()

    async def stop(self) -> None:
        """Disconnect cleanly so the account file is not left mid-write."""
        await self._client.stop()

    def is_connected(self) -> bool:
        """Whether the client currently holds a live connection."""
        return bool(self._client.is_connected)

    async def create_supergroup(self, title: str) -> int:
        chat = await self._client.create_supergroup(title)
        return int(chat.id)

    async def toggle_forum(self, chat_id: int) -> None:
        peer = await self._client.resolve_peer(chat_id)
        await self._client.invoke(
            raw.functions.channels.ToggleForum(channel=peer, enabled=True, tabs=False)
        )

    async def promote_bot(self, chat_id: int, bot_username: str) -> None:
        """Add the bot to the room, then give it the seven rights.

        By USERNAME, and added before promoted — both halves are forced by
        MTProto and were proven live (T20). A fresh session holds no access hash
        for a user it has never seen, so a bare numeric bot id answers
        PEER_ID_INVALID; a @username is resolved server-side. And a user who is
        not IN the chat cannot be made its administrator.
        """
        with contextlib.suppress(pyro_errors.UserAlreadyParticipant):
            await self._client.add_chat_members(chat_id, bot_username)
        await self._client.promote_chat_member(
            chat_id, bot_username, privileges=_bot_privileges()
        )

    async def set_permissions(self, chat_id: int) -> None:
        await self._client.set_chat_permissions(
            chat_id,
            _member_permissions(),
            use_independent_chat_permissions=USE_INDEPENDENT_CHAT_PERMISSIONS,
        )

    async def pin_general(self, chat_id: int) -> bool:
        """Pin General. A refusal is COSMETIC — the room works unpinned.

        Whether Telegram permits pinning topic 1 at all is unproven until the
        live-fire probe, so a clean RPC refusal returns False instead of failing
        the bootstrap that produced a perfectly usable pair of rooms.
        """
        peer = await self._client.resolve_peer(chat_id)
        try:
            await self._client.invoke(
                raw.functions.messages.UpdatePinnedForumTopic(
                    peer=peer, topic_id=GENERAL_TOPIC_ID, pinned=True
                )
            )
        except pyro_errors.FloodWait:
            raise
        except pyro_errors.RPCError as exc:
            await logger.awarning("room_general_pin_refused", reason=type(exc).__name__)
            return False
        return True

    async def set_title(self, chat_id: int, title: str) -> None:
        await self._client.set_chat_title(chat_id, title)

    async def set_photo(self, chat_id: int, path: str) -> None:
        await self._client.set_chat_photo(chat_id, photo=path)

    async def list_members(self, chat_id: int) -> tuple[int, ...]:
        """Every human id currently in the room. Bots are skipped."""
        ids: list[int] = []
        async for member in self._client.get_chat_members(chat_id):
            user = member.user
            if user is not None and not user.is_bot:
                ids.append(int(user.id))
        return tuple(ids)

    async def delete_message(self, group_id: int, message_id: int) -> None:
        """The observer's twin delete — the userbot's own creator rights."""
        await self._client.delete_messages(group_id, message_id)

    def watch_deletions(
        self, on_deleted: Callable[[int, tuple[int, ...]], Awaitable[None]]
    ) -> None:
        """Call back whenever a human deletes lines in a supergroup (T37, C5).

        The RAW update is the contract: pyrotgfork's high-level
        `on_deleted_messages` shape for supergroups is unverified, while
        `UpdateDeleteChannelMessages(channel_id, messages)` is a documented field
        set the smoke test pins at the installed version. Anything else on the
        raw stream is ignored — this handler sees every update there is."""

        @self._client.on_raw_update()
        async def _on_raw(
            _client: object, update: object, *_rest: object
        ) -> None:  # pragma: no cover — live wiring, probed at T20
            if isinstance(update, raw.types.UpdateDeleteChannelMessages):
                await on_deleted(
                    int(update.channel_id), tuple(int(m) for m in update.messages)
                )

        del _on_raw  # registered by the decorator; the name itself is not used


def as_flood_wait(exc: BaseException) -> FloodWaitError | None:
    """Turn pyrogram's FloodWait into the typed error the MCP can explain."""
    if isinstance(exc, pyro_errors.FloodWait):
        return FloodWaitError(int(exc.value))
    return None
