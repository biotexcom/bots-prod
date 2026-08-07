"""T31: ONE seam repaints EVERY copy — now N rooms, not one pair.

T7 built the seam for two copies in one chat. A lab holds a pair of rooms, so the
same send has four copies today; the seam enumerates them instead of reading two
message ids off `lab_sends` and the snapshot.
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import AsyncMock

import pytest
import structlog

from apps.lab.config import LabConfig
from apps.lab.features.board.card_sync import CardSyncDeps, sync_card_copies
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import LabSnapshot, build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository, SendSurface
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


def _snapshot(header_message_id: int | None = 11) -> LabSnapshot:
    snap = build_initial_snapshot(LabProgram.DONOR, "X")
    return snap.model_copy(update={"header_message_id": header_message_id})


def _deps(
    bot: AsyncMock,
    repo: LabRepository,
    registry: dict[int, LabConfig],
    surfaces: list[SendSurface],
) -> tuple[CardSyncDeps, AsyncMock]:
    rooms = AsyncMock(spec=LabRoomsRepository)
    rooms.surfaces_for.return_value = surfaces
    rooms.surface_in.return_value = surfaces[0] if surfaces else None
    return (
        CardSyncDeps(
            sender=GroupSender(bot, sleeper=_instant),
            repo=repo,
            rooms=rooms,
            registry=registry,
        ),
        rooms,
    )


def _repo(make_lab_send: Callable[..., LabSend]) -> LabRepository:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=10,
        topic_thread_id=55,
    )
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    return repo


def _edits(bot: AsyncMock) -> list[tuple[int, int]]:
    return [
        (c.kwargs["chat_id"], c.kwargs["message_id"])
        for c in bot.edit_message_text.await_args_list
    ]


_BOTH_ROOMS = [
    SendSurface(5, _UZ_ROOM, 55, 10, 11),
    SendSurface(5, _RU_ROOM, 66, 20, 21),
]


async def test_every_copy_is_repainted(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    bot = AsyncMock()
    deps, _rooms = _deps(bot, _repo(make_lab_send), registry, _BOTH_ROOMS)

    await sync_card_copies(deps, send_id=5, group_id=_UZ_GROUP, snapshot=_snapshot())

    # 2 rooms × 2 copies = 4 edits, each at its own chat and message id.
    assert sorted(_edits(bot)) == sorted(
        [
            (_UZ_GROUP, 11),
            (_UZ_GROUP, 10),
            (_RU_GROUP, 21),
            (_RU_GROUP, 20),
        ]
    )


async def test_each_copy_uses_its_room_language(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    bot = AsyncMock()
    deps, _rooms = _deps(bot, _repo(make_lab_send), registry, _BOTH_ROOMS)

    await sync_card_copies(deps, send_id=5, group_id=_UZ_GROUP, snapshot=_snapshot())

    by_chat: dict[int, list[str]] = {}
    for call in bot.edit_message_text.await_args_list:
        markup = call.kwargs.get("reply_markup")
        labels = (
            [b.text for row in markup.inline_keyboard for b in row] if markup else []
        )
        by_chat.setdefault(call.kwargs["chat_id"], []).extend(labels)
    # The board copy carries buttons; two rooms painted in one language would
    # give identical label sets.
    assert by_chat[_UZ_GROUP] != by_chat[_RU_GROUP]


async def test_a_lost_copy_is_recreated_and_the_others_still_repaint(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    from aiogram.exceptions import TelegramBadRequest

    bot = AsyncMock()
    bad = TelegramBadRequest(method=AsyncMock(), message="message to edit not found")

    def _edit(**kwargs: object) -> object:
        if kwargs.get("chat_id") == _RU_GROUP and kwargs.get("message_id") == 20:
            raise bad
        return AsyncMock()

    bot.edit_message_text.side_effect = _edit
    deps, _rooms = _deps(bot, _repo(make_lab_send), registry, _BOTH_ROOMS)

    await sync_card_copies(deps, send_id=5, group_id=_UZ_GROUP, snapshot=_snapshot())

    # The other three still repainted…
    assert len(_edits(bot)) == 4
    # …and the lost one was re-posted into ITS room, not the primary's.
    posted = [c.kwargs["chat_id"] for c in bot.send_rich_message.await_args_list]
    assert posted == [_RU_GROUP]


async def test_a_network_blip_in_one_room_never_blocks_the_next_rooms_repaint(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    """Post-work silent-failure review: `card_ops._EDIT_ERRORS` deliberately
    excludes network/server transients, so without a per-room boundary in
    `sync_card_copies` a blip on the FIRST room aborted every room after it —
    the stale-live-keyboard disease `86c0f8041` fixed, returning through a
    transient instead of a missing code path."""
    from aiogram.exceptions import TelegramNetworkError

    bot = AsyncMock()
    blip = TelegramNetworkError(method=AsyncMock(), message="connection reset")

    def _edit(**kwargs: object) -> object:
        if kwargs.get("chat_id") == _UZ_GROUP:
            raise blip
        return AsyncMock()

    bot.edit_message_text.side_effect = _edit
    deps, _rooms = _deps(bot, _repo(make_lab_send), registry, _BOTH_ROOMS)

    with structlog.testing.capture_logs() as logs:
        await sync_card_copies(
            deps, send_id=5, group_id=_UZ_GROUP, snapshot=_snapshot()
        )

    # The RU room's pair still repainted despite the UZ room's transient…
    ru_edits = [e for e in _edits(bot) if e[0] == _RU_GROUP]
    assert len(ru_edits) == 2
    # …and the failure was said out loud, never swallowed.
    assert any(e["event"] == "lab_card_copy_repaint_failed" for e in logs)


async def test_a_send_with_no_surface_rows_still_repaints_its_pair(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # A send created before mig lab/012 has no surface rows at all. Falling back
    # to the pre-rooms pair is what keeps it being repainted instead of silently
    # going stale.
    bot = AsyncMock()
    deps, _rooms = _deps(bot, _repo(make_lab_send), registry, [])

    await sync_card_copies(deps, send_id=5, group_id=_UZ_GROUP, snapshot=_snapshot())

    assert sorted(_edits(bot)) == sorted([(_UZ_GROUP, 11), (_UZ_GROUP, 10)])


async def test_a_caller_without_a_rooms_repository_repaints_one_pair(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # The pre-rooms contract, unchanged — every light unit test relies on it.
    bot = AsyncMock()
    deps = CardSyncDeps(
        sender=GroupSender(bot, sleeper=_instant), repo=_repo(make_lab_send)
    )

    await sync_card_copies(deps, send_id=5, group_id=_UZ_GROUP, snapshot=_snapshot())

    assert sorted(_edits(bot)) == sorted([(_UZ_GROUP, 11), (_UZ_GROUP, 10)])


async def test_a_room_with_only_a_board_card_repaints_just_that_one(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # C14: a room whose topic never opened has no header id. Its board card is
    # still current, and the twin room is untouched by the gap.
    bot = AsyncMock()
    deps, _rooms = _deps(
        bot,
        _repo(make_lab_send),
        registry,
        [
            SendSurface(5, _UZ_ROOM, 55, 10, 11),
            SendSurface(5, _RU_ROOM, None, 20, None),
        ],
    )

    await sync_card_copies(deps, send_id=5, group_id=_UZ_GROUP, snapshot=_snapshot())

    assert sorted(_edits(bot)) == sorted(
        [(_UZ_GROUP, 11), (_UZ_GROUP, 10), (_RU_GROUP, 20)]
    )
