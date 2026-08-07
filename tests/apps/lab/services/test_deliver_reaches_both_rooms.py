"""A manager's delivered question must reach EVERY room, not just the lab's own.

The gap this pins, found 2026-08-07 while auditing what E3 left: T38 gave the
bot's own words a both-rooms poster, but wired only the INTAKE outcome replies to
it. `BoardService.deliver_message` — the manager's and the doctor's question,
text AND files — kept posting into `cfg.primary_room` alone. So the people the
Russian room exists FOR could not see the question they had just asked.

The origin copy still posts here, unchanged: the ids it returns are the Q↔A
pairing anchors recorded as delivered refs. What is new is the fan-out.
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import AsyncMock

from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository, SendSurface
from apps.lab.services.board_service import BoardService
from libs.rooms.mirror import RoomMirror
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import two_rooms
from tests.apps.lab.services.conftest import _instant

LAB_ID = 7
UZ_GROUP = -1_001_000_000_001
RU_GROUP = -1_001_000_000_002
UZ_THREAD = 42
RU_THREAD = 77


async def test_a_delivered_question_lands_in_every_room(
    make_lab_send: Callable[..., LabSend],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=UZ_THREAD
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.closed_at.return_value = None
    repo.closing_event_at.return_value = None
    rooms = AsyncMock(spec=LabRoomsRepository)
    rooms.surfaces_for.return_value = [
        SendSurface(5, 1, UZ_THREAD, 900, None),
        SendSurface(5, 2, RU_THREAD, 901, None),
    ]
    mirror = AsyncMock(spec=RoomMirror)
    bot = AsyncMock(spec=Bot)
    sender = GroupSender(bot, sleeper=_instant)
    svc = BoardService(
        repo=repo,
        topic_service=AsyncMock(spec=TopicService),
        sender=sender,
        registry={
            LAB_ID: LabConfig(
                lab_id=LAB_ID, name="Lab", rooms=two_rooms(UZ_GROUP, RU_GROUP)
            )
        },
        delivered=AsyncMock(),
        rooms=rooms,
        mirror=mirror,
    )
    try:
        await svc.deliver_message(
            send_id=5,
            text_uz="<b>Aziza</b>: qachon tayyor?",
            files=[("f1", "photo")],
            sender_id=11,
        )
    finally:
        await sender.stop()

    # The origin copy is unchanged — it is what the delivered refs anchor on.
    assert bot.send_message.await_args.kwargs["chat_id"] == UZ_GROUP
    # …and the same line was handed to the fan-out, files included, so the other
    # room gets it under its own language.
    mirror.mirror_bot_post.assert_awaited_once()
    kwargs = mirror.mirror_bot_post.await_args.kwargs
    assert kwargs["origin"].group_id == UZ_GROUP
    # Post-work review: the pair WITH its languages — a room/language swap at
    # this call site must fail here, not only in the engine tests.
    assert {(r.group_id, r.language) for r in kwargs["rooms"]} == {
        (UZ_GROUP, "uz"),
        (RU_GROUP, "ru"),
    }
    assert kwargs["text"].files == (("f1", "photo"),)
    assert kwargs["text"].send_id == 5
    assert isinstance(kwargs["origin_message_id"], int)


async def test_a_lab_without_a_mirror_still_delivers(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """No mirror wired → the single copy, exactly as before. Every unit test
    written before the two-rooms concept builds this service."""
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=UZ_THREAD
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.closed_at.return_value = None
    repo.closing_event_at.return_value = None
    bot = AsyncMock(spec=Bot)
    sender = GroupSender(bot, sleeper=_instant)
    svc = BoardService(
        repo=repo,
        topic_service=AsyncMock(spec=TopicService),
        sender=sender,
        registry={
            LAB_ID: LabConfig(
                lab_id=LAB_ID, name="Lab", rooms=two_rooms(UZ_GROUP, RU_GROUP)
            )
        },
        delivered=AsyncMock(),
    )
    try:
        mid = await svc.deliver_message(
            send_id=5, text_uz="salom", files=[], sender_id=11
        )
    finally:
        await sender.stop()

    assert isinstance(mid, int)
