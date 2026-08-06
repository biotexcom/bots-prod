"""The command table: what a line on the socket is allowed to make the userbot do.

Seven verbs, no more. Everything the MCP wants is expressed as one of them, and
every body is wrapped so a Telegram-side refusal comes back as `Reply(ok=False)`
instead of killing the process — a daemon that dies on one bad command takes the
owner's whole session with it.

The userbot is reached through `UserbotPort`, not through pyrogram directly, so
the table is testable without a network, a session file, or an account.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from typing import Protocol

import structlog

from tooling.mcp.tg_rooms.daemon.protocol import (
    Command,
    ProtocolError,
    Reply,
    decode_command,
)

logger = structlog.get_logger(__name__)


class UserbotPort(Protocol):
    """The MTProto surface the commands need — the seam the tests drive."""

    async def create_supergroup(self, title: str) -> int: ...
    async def toggle_forum(self, chat_id: int) -> None: ...
    # By USERNAME, not id: a fresh MTProto session cannot resolve a bare bot id
    # (PEER_ID_INVALID, proven live at T20).
    async def promote_bot(self, chat_id: int, bot_username: str) -> None: ...
    async def set_permissions(self, chat_id: int) -> None: ...
    async def pin_general(self, chat_id: int) -> bool: ...
    async def set_title(self, chat_id: int, title: str) -> None: ...
    async def set_photo(self, chat_id: int, path: str) -> None: ...
    # Only the userbot can enumerate a supergroup — the Bot API has no such call,
    # which is why `sync_group_members` cannot be done bot-side.
    async def list_members(self, chat_id: int) -> tuple[int, ...]: ...


class FloodWaitError(Exception):
    """Telegram asked us to wait. Carries the seconds so the owner is told a number."""

    def __init__(self, seconds: int) -> None:
        super().__init__(f"flood wait: {seconds}s")
        self.seconds = seconds


def _require_int(args: Mapping[str, object], key: str) -> int:
    value = args.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{key} must be an integer")
    return value


def _require_str(args: Mapping[str, object], key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{key} must be a non-empty string")
    return value


async def _create_one_room(
    port: UserbotPort, title: str, bot_username: str
) -> dict[str, object]:
    """Create ONE room and bring it to a usable state.

    The order is not cosmetic: a supergroup must exist before it can become a
    forum, the bot must be an admin before permissions mean anything for it, and
    General can only be pinned once the forum is on.
    """
    chat_id = await port.create_supergroup(title)
    await port.toggle_forum(chat_id)
    await port.promote_bot(chat_id, bot_username)
    await port.set_permissions(chat_id)
    pinned = await port.pin_general(chat_id)
    return {"chat_id": chat_id, "title": title, "general_pinned": pinned}


async def _cmd_create_room_pair(port: UserbotPort, args: Mapping[str, object]) -> Reply:
    bot_username = _require_str(args, "bot_username")
    uz = await _create_one_room(port, _require_str(args, "title_uz"), bot_username)
    ru = await _create_one_room(port, _require_str(args, "title_ru"), bot_username)
    # A failed pin is COSMETIC (the plan's own rule): the pair is usable without
    # it, so the command still succeeds and the result says what happened.
    return Reply.success({"uz": uz, "ru": ru})


async def _cmd_set_permissions(port: UserbotPort, args: Mapping[str, object]) -> Reply:
    await port.set_permissions(_require_int(args, "chat_id"))
    return Reply.success()


async def _cmd_promote_bot(port: UserbotPort, args: Mapping[str, object]) -> Reply:
    await port.promote_bot(
        _require_int(args, "chat_id"), _require_str(args, "bot_username")
    )
    return Reply.success()


async def _cmd_pin_general(port: UserbotPort, args: Mapping[str, object]) -> Reply:
    pinned = await port.pin_general(_require_int(args, "chat_id"))
    return Reply.success({"general_pinned": pinned})


async def _cmd_rename_room(port: UserbotPort, args: Mapping[str, object]) -> Reply:
    await port.set_title(_require_int(args, "chat_id"), _require_str(args, "title"))
    return Reply.success()


async def _cmd_set_room_photo(port: UserbotPort, args: Mapping[str, object]) -> Reply:
    await port.set_photo(_require_int(args, "chat_id"), _require_str(args, "path"))
    return Reply.success()


async def _cmd_list_members(port: UserbotPort, args: Mapping[str, object]) -> Reply:
    members = await port.list_members(_require_int(args, "chat_id"))
    return Reply.success({"members": list(members)})


async def _cmd_ping(_port: UserbotPort, _args: Mapping[str, object]) -> Reply:
    return Reply.success({"pong": True})


type _Handler = Callable[[UserbotPort, Mapping[str, object]], Awaitable[Reply]]

_TABLE: Mapping[str, _Handler] = {
    "create_room_pair": _cmd_create_room_pair,
    "set_permissions": _cmd_set_permissions,
    "promote_bot": _cmd_promote_bot,
    "pin_general": _cmd_pin_general,
    "rename_room": _cmd_rename_room,
    "set_room_photo": _cmd_set_room_photo,
    "list_members": _cmd_list_members,
    "ping": _cmd_ping,
}


async def dispatch(command: Command, port: UserbotPort) -> Reply:
    """Run one command. Every failure becomes a Reply — nothing propagates."""
    handler = _TABLE.get(command.name)
    if handler is None:  # pragma: no cover — decode_command already refused it
        return Reply.failure(f"unknown command: {command.name}")
    await logger.ainfo("tg_rooms_command_started", command=command.name)
    try:
        reply = await handler(port, command.args)
    except FloodWaitError as exc:
        await logger.aerror("tg_rooms_command_flood_wait", command=command.name)
        return Reply.failure(f"FloodWait: wait {exc.seconds}s")
    except ValueError as exc:
        return Reply.failure(f"bad arguments: {exc}")
    except Exception as exc:  # the process must survive ANY Telegram-side error
        # Narrower is not possible here: pyrogram raises one subclass per
        # Telegram error code, the set is generated, and the daemon's contract is
        # that NO command can kill it. The type name is carried into the reply so
        # the owner sees exactly what Telegram said.
        await logger.aexception("tg_rooms_command_failed", command=command.name)
        return Reply.failure(f"{type(exc).__name__}: {exc}")
    await logger.ainfo("tg_rooms_command_completed", command=command.name, ok=reply.ok)
    return reply


async def handle_line(line: str | bytes, port: UserbotPort) -> Reply:
    """Decode one socket line and run it. Malformed input answers, never raises."""
    try:
        command = decode_command(line)
    except ProtocolError as exc:
        return Reply.failure(str(exc))
    return await dispatch(command, port)
