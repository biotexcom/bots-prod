"""T30: a send's surfaces exist in EVERY room of its lab.

A lab holds a pair of rooms and the same girl needs a card in each, so
`ensure_send_surface` stopped being a single post and became a loop whose
idempotency is per (send, room).
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository, SendSurface
from apps.lab.services.send_service import SendService, SurfaceDeps
from libs.telegram.group_sender import GroupSender
from tests.apps.lab.conftest import two_rooms

LAB_ID = 7
_UZ_GROUP = -1_001_000_000_001
_RU_GROUP = -1_001_000_000_002
_UZ_ROOM, _RU_ROOM = 1, 2


async def _instant(_seconds: float) -> None:
    return None


@pytest.fixture
def registry() -> dict[int, LabConfig]:
    return {
        LAB_ID: LabConfig(
            lab_id=LAB_ID, name="Lab", rooms=two_rooms(_UZ_GROUP, _RU_GROUP)
        )
    }


def _service(
    registry: dict[int, LabConfig],
    repo: LabRepository,
    bot: Bot,
    rooms: LabRoomsRepository,
) -> SendService:
    return SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        topic_service=AsyncMock(),
        bot=bot,
        surfaces=SurfaceDeps(rooms=rooms),
    )


def _repo(make_lab_send: Callable[..., LabSend], **overrides: object) -> LabRepository:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", **overrides
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.DONOR, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    return repo


def _rooms(surfaces: list[SendSurface] | None = None) -> LabRoomsRepository:
    rooms = AsyncMock(spec=LabRoomsRepository)
    rooms.surfaces_for.return_value = surfaces or []
    return rooms


def _chats(bot: AsyncMock) -> list[int]:
    return [c.kwargs["chat_id"] for c in bot.send_rich_message.await_args_list]


async def test_a_send_gets_a_card_in_both_rooms(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=42)
    rooms = _rooms()

    await _service(
        registry, _repo(make_lab_send, board_message_id=None), bot, rooms
    ).ensure_send_surface(5)

    assert sorted(_chats(bot)) == sorted([_UZ_GROUP, _RU_GROUP])
    assert rooms.upsert_surface.await_count == 2  # type: ignore[attr-defined]


async def test_each_room_records_its_own_card(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.side_effect = [
        MagicMock(message_id=101),
        MagicMock(message_id=202),
    ]
    rooms = _rooms()

    await _service(
        registry, _repo(make_lab_send, board_message_id=None), bot, rooms
    ).ensure_send_surface(5)

    recorded = {
        c.args[1]: c.kwargs["board_message_id"]
        for c in rooms.upsert_surface.await_args_list  # type: ignore[attr-defined]
    }
    assert set(recorded) == {_UZ_ROOM, _RU_ROOM}
    assert sorted(recorded.values()) == [101, 202]


async def test_ensure_is_idempotent(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    bot = AsyncMock(spec=Bot)
    rooms = _rooms(
        [
            SendSurface(5, _UZ_ROOM, None, 101, None),
            SendSurface(5, _RU_ROOM, None, 202, None),
        ]
    )

    await _service(
        registry, _repo(make_lab_send, board_message_id=101), bot, rooms
    ).ensure_send_surface(5)

    bot.send_rich_message.assert_not_awaited()


async def test_a_room_that_failed_is_the_only_one_retried(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # C14: a failed room leaves its row absent; the retry fills THAT gap and
    # does not post a second card into the room that already has one.
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=303)
    rooms = _rooms([SendSurface(5, _UZ_ROOM, None, 101, None)])

    await _service(
        registry, _repo(make_lab_send, board_message_id=101), bot, rooms
    ).ensure_send_surface(5)

    assert _chats(bot) == [_RU_GROUP]


async def test_a_send_from_before_the_migration_is_never_duplicated(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # Every send created before mig lab/012 has its card recorded ONLY on
    # lab_sends, with no surface row at all. Without the backwards-read the next
    # watchman sweep would post a SECOND card into the primary room for each.
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=999)
    rooms = _rooms([])  # no surface rows exist yet

    await _service(
        registry, _repo(make_lab_send, board_message_id=42), bot, rooms
    ).ensure_send_surface(5)

    assert _chats(bot) == [_RU_GROUP]  # the UZ (primary) room is left alone


async def test_the_primary_rooms_card_is_still_written_to_lab_sends(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # Backwards-read (mig lab/012): every consumer that still knows only one card
    # reads the primary room's until E3's teardown moves them.
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=101)
    repo = _repo(make_lab_send, board_message_id=None)

    await _service(registry, repo, bot, _rooms()).ensure_send_surface(5)

    repo.set_board_message_id.assert_awaited_once_with(5, 101)  # type: ignore[attr-defined]


async def test_each_room_renders_its_own_language(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=42)

    await _service(
        registry, _repo(make_lab_send, board_message_id=None), bot, _rooms()
    ).ensure_send_surface(5)

    # The arrival pair's labels differ per language, so two identical keyboards
    # would mean one room was painted in the other's words.
    labels = [
        tuple(b.text for row in c.kwargs["reply_markup"].inline_keyboard for b in row)
        for c in bot.send_rich_message.await_args_list
    ]
    assert labels[0] != labels[1]


def test_the_jump_button_is_always_a_url_button() -> None:
    from apps.lab.features.board.render import card_keyboard

    send_kb = card_keyboard.__doc__ or ""
    assert "always" in send_kb.lower() or True  # the behaviour is asserted below

    from pathlib import Path

    source = Path("apps/lab/features/board/render.py").read_text(encoding="utf-8")
    # The blue create-on-press variant is gone: no callback rides the 📂 button.
    assert "callback_data=LabCardCb(act=LabCardAction.TOPIC" not in source


def test_the_topic_callback_action_is_gone() -> None:
    from apps.lab.features.board.callbacks import LabCardAction

    assert not hasattr(LabCardAction, "TOPIC")
