"""The eight tools, driven against fakes (plan T18 test 4)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from tooling.mcp.tg_rooms.daemon.protocol import Command, Reply
from tooling.mcp.tg_rooms.ops_prod import OPS
from tooling.mcp.tg_rooms.profiles import Profile
from tooling.mcp.tg_rooms.server import (
    DAEMON_DOWN,
    TOOL_CORES,
    DaemonDown,
    add_lab_operator_core,
    bootstrap_lab_core,
    sync_group_members_core,
)

_UZ_GROUP = -1_000_000_000_001
_RU_GROUP = -1_000_000_000_002


def _profile(name: str = "dev") -> Profile:
    return Profile(
        name=name,  # type: ignore[arg-type]
        api_id=1,
        api_hash="x",
        session_dir=Path("/nowhere"),
        socket_path=Path("/nowhere/tg_rooms.sock"),
        dsn="postgresql://localhost/none",
        bot_token="1:token",
    )


class FakeDaemon:
    """Answers the two verbs the tools use; records every command."""

    def __init__(self, *, up: bool = True, members: dict[int, list[int]] | None = None):
        self.up = up
        self.members = members or {}
        self.asked: list[Command] = []

    async def ask(self, command: Command) -> Reply:
        if not self.up:
            raise DaemonDown(DAEMON_DOWN)
        self.asked.append(command)
        if command.name == "create_room_pair":
            return Reply.success(
                {
                    "uz": {"chat_id": _UZ_GROUP, "general_pinned": True},
                    "ru": {"chat_id": _RU_GROUP, "general_pinned": True},
                }
            )
        if command.name == "list_members":
            chat_id = int(command.args["chat_id"])  # type: ignore[call-overload]
            return Reply.success({"members": self.members.get(chat_id, [])})
        return Reply.success({"pong": True})


class FakeStore:
    """An in-memory `rooms` table plus whatever else an op writes."""

    def __init__(self, roster: list[int] | None = None) -> None:
        self.rooms: list[dict[str, object]] = []
        self.writes: list[tuple[str, list[object]]] = []
        self.roster = roster or []

    async def run(self, op: str, params: Sequence[object]) -> list[dict[str, object]]:
        assert op in OPS, op  # the tools may only use ops that really exist
        self.writes.append((op, list(params)))
        if op == "create_room":
            room = {
                "id": len(self.rooms) + 1,
                "language": params[2],
                "group_id": params[3],
                "invite_link": None,
            }
            self.rooms.append(room)
            return [{"id": room["id"]}]
        if op == "set_invite_link":
            self.rooms[int(params[0]) - 1]["invite_link"] = params[1]  # type: ignore[call-overload]
            return [{"id": params[0]}]
        if op == "rooms_for_lab":
            return list(self.rooms)
        if op == "roster_of_lab":
            return [{"telegram_id": tid} for tid in self.roster]
        return [{"id": 1}]


class FakeLinks:
    async def create(self, group_id: int) -> str:
        return "https://t.me/+room" + str(abs(group_id))


async def test_bootstrap_writes_exactly_two_rooms_and_returns_two_links() -> None:
    daemon, store = FakeDaemon(), FakeStore()
    result = await bootstrap_lab_core(
        _profile(),
        lab_id=5,
        title_uz="Lab UZ",
        title_ru="Лаб RU",
        bot_username="clinic_bot",
        daemon=daemon,
        store=store,
        links=FakeLinks(),
    )
    assert [w[0] for w in store.writes].count("create_room") == 2
    assert {r["language"] for r in store.rooms} == {"uz", "ru"}
    assert set(result) == {"uz", "ru"}
    assert all("invite_link" in room for room in result.values())  # type: ignore[operator]


async def test_bootstrap_records_one_room_per_language_against_the_lab() -> None:
    daemon, store = FakeDaemon(), FakeStore()
    await bootstrap_lab_core(
        _profile(),
        5,
        "Lab UZ",
        "Лаб RU",
        "clinic_bot",
        daemon=daemon,
        store=store,
        links=FakeLinks(),
    )
    creates = [params for op, params in store.writes if op == "create_room"]
    assert creates == [
        ["lab", 5, "uz", _UZ_GROUP],
        ["lab", 5, "ru", _RU_GROUP],
    ]


async def test_bootstrap_uses_the_owners_titles_verbatim() -> None:
    daemon, store = FakeDaemon(), FakeStore()
    await bootstrap_lab_core(
        _profile(),
        5,
        "Sirdaryo laboratoriyasi",
        "Лаборатория Сырдарья",
        "clinic_bot",
        daemon=daemon,
        store=store,
        links=FakeLinks(),
    )
    pair = next(c for c in daemon.asked if c.name == "create_room_pair")
    assert pair.args["title_uz"] == "Sirdaryo laboratoriyasi"
    assert pair.args["title_ru"] == "Лаборатория Сырдарья"


async def test_a_down_daemon_says_so_in_words() -> None:
    with pytest.raises(DaemonDown, match="userbot daemon is not running"):
        await bootstrap_lab_core(
            _profile(),
            5,
            "a",
            "b",
            "clinic_bot",
            daemon=FakeDaemon(up=False),
            store=FakeStore(),
            links=FakeLinks(),
        )


async def test_the_daemon_is_pinged_before_anything_is_created() -> None:
    daemon, store = FakeDaemon(), FakeStore()
    await bootstrap_lab_core(
        _profile(),
        5,
        "a",
        "b",
        "clinic_bot",
        daemon=daemon,
        store=store,
        links=FakeLinks(),
    )
    assert daemon.asked[0].name == "ping"


async def test_adding_an_operator_never_touches_a_group_only_the_roster() -> None:
    store = FakeStore()
    store.rooms.append(
        {"id": 1, "language": "uz", "group_id": _UZ_GROUP, "invite_link": "L"}
    )
    result = await add_lab_operator_core(_profile(), 5, 8542208463, store=store)
    assert ("add_lab_operator", [5, 8542208463]) in store.writes
    assert result["invite_links"] == {"uz": "L"}


async def test_sync_reports_both_directions() -> None:
    store = FakeStore(roster=[100, 200])
    store.rooms.append(
        {"id": 1, "language": "uz", "group_id": _UZ_GROUP, "invite_link": "L"}
    )
    daemon = FakeDaemon(members={_UZ_GROUP: [100, 999]})
    report = await sync_group_members_core(_profile(), 5, store=store, daemon=daemon)
    assert report["uz"] == {
        "strangers_in_the_room": [999],
        "roster_never_joined": [200],
    }


def test_the_mcp_exposes_exactly_the_eight_named_tools() -> None:
    assert set(TOOL_CORES) == {
        "bootstrap_lab",
        "add_manager",
        "deactivate_manager",
        "add_lab_operator",
        "remove_lab_operator",
        "sync_group_members",
        "rename_room",
        "set_room_photo",
    }
