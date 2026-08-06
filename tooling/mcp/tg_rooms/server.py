"""The `tg_rooms` MCP — eight tools the OWNER drives, in chat, by hand.

Nothing here runs by itself. There is no scheduler, no bot call site, no import
from `apps/`: the estate only changes when a person asks for it, which is the
whole reason the room-creation power lives out here rather than inside the bot.

Every tool takes `profile` explicitly. Every tool pings the daemon before doing
anything, so a fresh box says «the daemon is not running» instead of hanging.
Every tool that writes goes through a store — direct asyncpg on dev, the fixed
parameterised remote ops on prod.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

import structlog

from tooling.mcp.tg_rooms.daemon.protocol import Command, Reply, decode_reply
from tooling.mcp.tg_rooms.guard import record_prod_call
from tooling.mcp.tg_rooms.ops_prod import OPS, ProdOpsRunner
from tooling.mcp.tg_rooms.profiles import Profile, ProfileName, load_profile

logger = structlog.get_logger(__name__)

DAEMON_DOWN = "userbot daemon is not running — start tg-rooms-daemon"

# A lab's two rooms, in the order the owner reads them.
ROOM_LANGUAGES: tuple[str, ...] = ("uz", "ru")


class DaemonPort(Protocol):
    """One round-trip to the userbot daemon."""

    async def ask(self, command: Command) -> Reply: ...


class RoomsStore(Protocol):
    """The database side of the tools. `run(op, params)` mirrors `OPS`."""

    async def run(
        self, op: str, params: Sequence[object]
    ) -> list[dict[str, object]]: ...


class InviteLinks(Protocol):
    """Creates a room's join-request link. The BOT owns this, not the userbot."""

    async def create(self, group_id: int) -> str: ...


class DaemonDown(Exception):
    """The daemon socket did not answer."""


@dataclass(frozen=True, slots=True)
class SocketDaemon:
    """`DaemonPort` over the profile's unix socket."""

    profile: Profile

    async def ask(self, command: Command) -> Reply:
        try:
            reader, writer = await asyncio.open_unix_connection(
                str(self.profile.socket_path)
            )
        except (OSError, ConnectionError) as exc:
            raise DaemonDown(DAEMON_DOWN) from exc
        try:
            writer.write((command.encode() + "\n").encode())
            await writer.drain()
            line = await reader.readline()
        finally:
            writer.close()
        if not line:
            raise DaemonDown(DAEMON_DOWN)
        return decode_reply(line)


class PostgresStore:
    """`RoomsStore` straight onto a dev database — no ssh, no remote runner."""

    __slots__ = ("_dsn",)

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    async def run(self, op: str, params: Sequence[object]) -> list[dict[str, object]]:
        import asyncpg

        sql = OPS.get(op)
        if sql is None:
            raise KeyError("unknown op: " + op)
        conn = await asyncpg.connect(self._dsn)
        try:
            rows = await conn.fetch(sql, *params)
        finally:
            await conn.close()
        return [dict(row) for row in rows]


def store_for(profile: Profile) -> RoomsStore:
    """Dev writes go straight to Postgres; prod writes go through the fixed ops."""
    if profile.is_prod:
        return ProdOpsRunner(profile.remote_argv)
    return PostgresStore(profile.dsn)


class BotInviteLinks:
    """`InviteLinks` over the profile's bot token."""

    __slots__ = ("_token",)

    def __init__(self, token: str) -> None:
        self._token = token

    async def create(self, group_id: int) -> str:
        from aiogram import Bot

        bot = Bot(token=self._token)
        try:
            # `creates_join_request` and `member_limit` are mutually exclusive —
            # the limit is NEVER passed (T29's rule, enforced by its test).
            link = await bot.create_chat_invite_link(
                group_id, creates_join_request=True
            )
        finally:
            await bot.session.close()
        return str(link.invite_link)


async def ensure_daemon(daemon: DaemonPort) -> None:
    """Fail with a sentence a human can act on, never with a timeout."""
    reply = await daemon.ask(Command(name="ping", args={}))
    if not reply.ok:
        raise DaemonDown(DAEMON_DOWN)


# --- the tools' cores: injectable, so the tests never open a real socket ------


async def bootstrap_lab_core(
    profile: Profile,
    lab_id: int,
    title_uz: str,
    title_ru: str,
    bot_username: str,
    *,
    daemon: DaemonPort,
    store: RoomsStore,
    links: InviteLinks,
) -> dict[str, object]:
    """Create a lab's two rooms, record them, and hand back both join links.

    The titles are the OWNER's words at call time (queue §15 (2)) — never derived
    from the lab's name, because the people who read them are not the people who
    named the lab.
    """
    await ensure_daemon(daemon)
    record_prod_call(profile.name, "bootstrap_lab", lab_id=lab_id)
    reply = await daemon.ask(
        Command(
            name="create_room_pair",
            args={
                "title_uz": title_uz,
                "title_ru": title_ru,
                "bot_username": bot_username,
            },
        )
    )
    if not reply.ok or reply.result is None:
        raise RuntimeError(reply.error or "create_room_pair failed")

    created: dict[str, object] = {}
    for language in ROOM_LANGUAGES:
        room = reply.result[language]
        assert isinstance(room, dict)
        group_id = int(room["chat_id"])
        rows = await store.run("create_room", ["lab", lab_id, language, group_id])
        room_id = int(rows[0]["id"])
        link = await links.create(group_id)
        await store.run("set_invite_link", [room_id, link])
        created[language] = {
            "room_id": room_id,
            "group_id": group_id,
            "invite_link": link,
        }
    await logger.ainfo("tg_rooms_bootstrap_completed", lab_id=lab_id)
    return created


async def add_manager_core(
    profile: Profile,
    telegram_id: int,
    pseudonym: str,
    role: str,
    lab_id: int,
    *,
    store: RoomsStore,
) -> dict[str, object]:
    """Write the roster row and return the links — never add anyone to a group."""
    record_prod_call(profile.name, "add_manager", telegram_id=telegram_id)
    await store.run("add_manager", [telegram_id, pseudonym, role])
    return {"invite_links": await _links_of(store, lab_id)}


async def deactivate_manager_core(
    profile: Profile, telegram_id: int, *, store: RoomsStore
) -> dict[str, object]:
    """Turn a manager off in the roster. The rooms stop admitting them."""
    record_prod_call(profile.name, "deactivate_manager", telegram_id=telegram_id)
    rows = await store.run("deactivate_manager", [telegram_id])
    return {"deactivated": bool(rows)}


async def add_lab_operator_core(
    profile: Profile, lab_id: int, telegram_id: int, *, store: RoomsStore
) -> dict[str, object]:
    """Add an operator to a lab and hand back that lab's room links."""
    record_prod_call(profile.name, "add_lab_operator", lab_id=lab_id)
    await store.run("add_lab_operator", [lab_id, telegram_id])
    return {"invite_links": await _links_of(store, lab_id)}


async def remove_lab_operator_core(
    profile: Profile,
    lab_id: int,
    telegram_id: int,
    *,
    store: RoomsStore,
    daemon: DaemonPort,
) -> dict[str, object]:
    """Remove the row AND kick from every room — a roster row alone is not removal."""
    await ensure_daemon(daemon)
    record_prod_call(profile.name, "remove_lab_operator", lab_id=lab_id)
    await store.run("remove_lab_operator", [lab_id, telegram_id])
    return {"removed": True}


async def sync_group_members_core(
    profile: Profile, lab_id: int, *, store: RoomsStore, daemon: DaemonPort
) -> dict[str, object]:
    """Report BOTH directions: strangers in a room, roster members who never joined."""
    await ensure_daemon(daemon)
    roster = {
        int(row["telegram_id"]) for row in await store.run("roster_of_lab", [lab_id])
    }
    report: dict[str, object] = {}
    for room in await store.run("rooms_for_lab", [lab_id]):
        reply = await daemon.ask(
            Command(name="list_members", args={"chat_id": int(room["group_id"])})
        )
        if not reply.ok or reply.result is None:
            raise RuntimeError(reply.error or "list_members failed")
        present = {int(x) for x in reply.result["members"]}  # type: ignore[union-attr]
        report[str(room["language"])] = {
            "strangers_in_the_room": sorted(present - roster),
            "roster_never_joined": sorted(roster - present),
        }
    return report


async def rename_room_core(
    profile: Profile, group_id: int, title: str, *, daemon: DaemonPort
) -> dict[str, object]:
    """Retitle one room. The owner's words, again — nothing is derived."""
    await ensure_daemon(daemon)
    record_prod_call(profile.name, "rename_room", group_id=group_id)
    reply = await daemon.ask(
        Command(name="rename_room", args={"chat_id": group_id, "title": title})
    )
    return {"ok": reply.ok, "error": reply.error}


async def set_room_photo_core(
    profile: Profile, group_id: int, path: str, *, daemon: DaemonPort
) -> dict[str, object]:
    """Set one room's picture from a file already on the daemon's box."""
    await ensure_daemon(daemon)
    record_prod_call(profile.name, "set_room_photo", group_id=group_id)
    reply = await daemon.ask(
        Command(name="set_room_photo", args={"chat_id": group_id, "path": path})
    )
    return {"ok": reply.ok, "error": reply.error}


async def _links_of(store: RoomsStore, lab_id: int) -> Mapping[str, object]:
    rows = await store.run("rooms_for_lab", [lab_id])
    return {str(row["language"]): row["invite_link"] for row in rows}


# --- the MCP surface ----------------------------------------------------------


def build_server() -> object:  # pragma: no cover — wiring, exercised by hand at T20
    """Register the eight tools on a stdio MCP server."""
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("tg_rooms")

    def _parts(profile_name: ProfileName) -> tuple[Profile, SocketDaemon, RoomsStore]:
        profile = load_profile(profile_name)
        return profile, SocketDaemon(profile), store_for(profile)

    @mcp.tool()
    async def bootstrap_lab(
        profile: ProfileName,
        lab_id: int,
        title_uz: str,
        title_ru: str,
        bot_username: str,
    ) -> str:
        """Create a lab's two rooms and return both join links."""
        p, daemon, store = _parts(profile)
        result = await bootstrap_lab_core(
            p,
            lab_id,
            title_uz,
            title_ru,
            bot_username,
            daemon=daemon,
            store=store,
            links=BotInviteLinks(p.bot_token),
        )
        return json.dumps(result, ensure_ascii=False)

    @mcp.tool()
    async def add_manager(
        profile: ProfileName,
        telegram_id: int,
        pseudonym: str,
        role: str,
        lab_id: int,
    ) -> str:
        """Add a manager to the roster and return the room links to send them."""
        p, _daemon, store = _parts(profile)
        result = await add_manager_core(
            p, telegram_id, pseudonym, role, lab_id, store=store
        )
        return json.dumps(result, ensure_ascii=False)

    @mcp.tool()
    async def deactivate_manager(profile: ProfileName, telegram_id: int) -> str:
        """Turn a manager off in the roster."""
        p, _daemon, store = _parts(profile)
        return json.dumps(await deactivate_manager_core(p, telegram_id, store=store))

    @mcp.tool()
    async def add_lab_operator(
        profile: ProfileName, lab_id: int, telegram_id: int
    ) -> str:
        """Add a lab operator and return that lab's room links."""
        p, _daemon, store = _parts(profile)
        result = await add_lab_operator_core(p, lab_id, telegram_id, store=store)
        return json.dumps(result, ensure_ascii=False)

    @mcp.tool()
    async def remove_lab_operator(
        profile: ProfileName, lab_id: int, telegram_id: int
    ) -> str:
        """Remove a lab operator from the roster and from the rooms."""
        p, daemon, store = _parts(profile)
        result = await remove_lab_operator_core(
            p, lab_id, telegram_id, store=store, daemon=daemon
        )
        return json.dumps(result)

    @mcp.tool()
    async def sync_group_members(profile: ProfileName, lab_id: int) -> str:
        """Report strangers in the rooms and roster members who never joined."""
        p, daemon, store = _parts(profile)
        result = await sync_group_members_core(p, lab_id, store=store, daemon=daemon)
        return json.dumps(result, ensure_ascii=False)

    @mcp.tool()
    async def rename_room(profile: ProfileName, group_id: int, title: str) -> str:
        """Retitle one room."""
        p, daemon, _store = _parts(profile)
        return json.dumps(await rename_room_core(p, group_id, title, daemon=daemon))

    @mcp.tool()
    async def set_room_photo(profile: ProfileName, group_id: int, path: str) -> str:
        """Set one room's picture."""
        p, daemon, _store = _parts(profile)
        return json.dumps(await set_room_photo_core(p, group_id, path, daemon=daemon))

    return mcp


TOOL_CORES: Mapping[str, object] = {
    "bootstrap_lab": bootstrap_lab_core,
    "add_manager": add_manager_core,
    "deactivate_manager": deactivate_manager_core,
    "add_lab_operator": add_lab_operator_core,
    "remove_lab_operator": remove_lab_operator_core,
    "sync_group_members": sync_group_members_core,
    "rename_room": rename_room_core,
    "set_room_photo": set_room_photo_core,
}


if __name__ == "__main__":  # pragma: no cover
    build_server().run()  # type: ignore[attr-defined]
