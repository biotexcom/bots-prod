"""The command table (plan T17 test 2)."""

from __future__ import annotations

from tests.tooling.mcp.tg_rooms.fakes import ExplodingUserbot, FakeUserbot
from tooling.mcp.tg_rooms.daemon.commands import dispatch, handle_line
from tooling.mcp.tg_rooms.daemon.protocol import Command

_BOOTSTRAP_ORDER = [
    "create_supergroup",
    "toggle_forum",
    "promote_bot",
    "set_permissions",
    "pin_general",
]


def _pair_command() -> Command:
    return Command(
        name="create_room_pair",
        args={"title_uz": "Lab UZ", "title_ru": "Лаб RU", "bot_username": "clinic_bot"},
    )


async def test_create_room_pair_runs_the_bootstrap_order_for_both_rooms() -> None:
    bot = FakeUserbot()
    reply = await dispatch(_pair_command(), bot)
    assert reply.ok
    # One full bootstrap per room, in order, never interleaved.
    assert bot.verbs == _BOOTSTRAP_ORDER * 2


async def test_create_room_pair_creates_the_uz_room_first_then_the_ru_one() -> None:
    bot = FakeUserbot()
    reply = await dispatch(_pair_command(), bot)
    assert reply.result is not None
    titles = [title for name, title in bot.calls if name == "create_supergroup"]
    assert titles == ["Lab UZ", "Лаб RU"]
    assert reply.result["uz"] == {
        "chat_id": -1_000_000_000_001,
        "title": "Lab UZ",
        "general_pinned": True,
    }
    assert reply.result["ru"] == {
        "chat_id": -1_000_000_000_002,
        "title": "Лаб RU",
        "general_pinned": True,
    }


async def test_a_refused_general_pin_is_a_cosmetic_skip_not_a_failure() -> None:
    bot = FakeUserbot(pin_succeeds=False)
    reply = await dispatch(_pair_command(), bot)
    assert reply.ok is True
    assert reply.result is not None
    assert reply.result["uz"]["general_pinned"] is False  # type: ignore[index]


async def test_the_bot_is_promoted_in_every_room_it_must_run() -> None:
    bot = FakeUserbot()
    await dispatch(_pair_command(), bot)
    promotions = [args for name, args in bot.calls if name == "promote_bot"]
    assert promotions == [
        (-1_000_000_000_001, "clinic_bot"),
        (-1_000_000_000_002, "clinic_bot"),
    ]


async def test_a_telegram_refusal_becomes_a_reply_not_a_crash() -> None:
    reply = await dispatch(_pair_command(), ExplodingUserbot())
    assert reply.ok is False
    assert reply.error is not None
    assert "RuntimeError" in reply.error and "CHAT_ADMIN_REQUIRED" in reply.error


async def test_missing_arguments_answer_instead_of_raising() -> None:
    reply = await dispatch(
        Command(name="rename_room", args={"chat_id": 1}), FakeUserbot()
    )
    assert reply.ok is False
    assert reply.error == "bad arguments: title must be a non-empty string"


async def test_ping_answers_without_touching_the_userbot() -> None:
    bot = FakeUserbot()
    reply = await dispatch(Command(name="ping", args={}), bot)
    assert reply.ok and reply.result == {"pong": True}
    assert bot.calls == []


async def test_rename_and_photo_reach_the_userbot() -> None:
    bot = FakeUserbot()
    await dispatch(Command(name="rename_room", args={"chat_id": -1, "title": "X"}), bot)
    await dispatch(
        Command(name="set_room_photo", args={"chat_id": -1, "path": "/tmp/x.jpg"}), bot
    )
    assert bot.calls == [("set_title", (-1, "X")), ("set_photo", (-1, "/tmp/x.jpg"))]


async def test_a_malformed_line_answers_and_never_raises() -> None:
    reply = await handle_line("{not json", FakeUserbot())
    assert reply.ok is False
    assert reply.error is not None and reply.error.startswith("not JSON")


async def test_a_good_line_runs_end_to_end() -> None:
    reply = await handle_line(Command(name="ping", args={}).encode(), FakeUserbot())
    assert reply.ok and reply.result == {"pong": True}
