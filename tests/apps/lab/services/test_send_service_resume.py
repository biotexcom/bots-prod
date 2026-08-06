"""fix-1 T12 (F2-27/F2-28): a half-posted lab send is resumable.

Live shape: the board-card post crashed AFTER the DB row was committed, leaving
«пол-отправки» — a send row with no board card and no topic, invisible to
everyone. `ensure_send_surface` fills ONLY the missing half and is safe to call
any number of times (the fix-3 F2-29 background sender is its next caller).
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import SendMessage

from apps.lab.config import LabConfig
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.lab_send_watchman import drain_pending_surface_tasks
from apps.lab.services.send_service import SendService
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import one_room, rich_groups

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

LAB_ID = 1
GROUP_ID = -100_1


async def _instant(_s: float) -> None:
    return None


def _registry() -> dict[int, LabConfig]:
    return {LAB_ID: LabConfig(lab_id=LAB_ID, name="Lab", rooms=one_room(GROUP_ID))}


def _service(repo: LabRepository, bot: Bot, topics: TopicService) -> SendService:
    return SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=_registry(),
        topic_service=topics,
        bot=bot,
    )


async def test_half_send_is_resumable(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """F2-29: create_send no longer raises on a board-card crash — the
    background attempt swallows it (WARNING), and ensure_send_surface stays
    resumable (unchanged: this is the watchman sweep's retry target)."""
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    # the send row exists but never got its board card
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=None
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    # fix-3 §4.4: a WRONG-TYPE refusal no longer strands the card (it degrades
    # to a document — see the test below), so the resume path is pinned with a
    # failure that really does leave nothing posted.
    bot.send_rich_message.side_effect = TelegramNetworkError(
        method=SendMessage(chat_id=1, text="x"), message="connection reset"
    )
    bot.send_document.side_effect = TelegramNetworkError(
        method=SendMessage(chat_id=1, text="x"), message="connection reset"
    )
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    send_id = await svc.create_send(
        lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="photo_1"
    )
    await drain_pending_surface_tasks()

    assert send_id == 5  # create_send survived the background crash
    repo.set_board_message_id.assert_not_awaited()  # the half-send persists

    bot.send_rich_message.side_effect = None
    bot.send_document.side_effect = None
    bot.send_rich_message.return_value = MagicMock(message_id=44)

    await svc.ensure_send_surface(5)

    repo.set_board_message_id.assert_awaited_once_with(5, 44)


async def test_a_document_typed_passport_still_gets_its_board_card(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """fix-3 §4.4, the live 2026-07-30 crash: the passport rode a DOCUMENT
    file_id, `sendPhoto` answered «can't use file of type Document as Photo»,
    and the girl never got a board card.

    queue №10 removed the failure instead of degrading after it: the kind is
    resolved BEFORE the send, so a document id never reaches the photo block
    and the card posts with no top image. The promise this test has always
    made is the one that matters and it is unchanged — she gets her card, with
    its keyboard, bound to the send."""
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=None
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=44)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    await svc.ensure_send_surface(5)

    bot.send_rich_message.assert_awaited_once()
    kwargs = bot.send_rich_message.await_args.kwargs
    tree = kwargs["rich_message"].model_dump(exclude_none=True)
    assert not any(b.get("type") == "photo" for b in tree["blocks"])
    assert rich_groups(kwargs["rich_message"])  # the checklist is all there
    assert kwargs["reply_markup"] is not None
    repo.set_board_message_id.assert_awaited_once_with(5, 44)


async def test_ensure_is_idempotent(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """A send whose surface is complete gets NOTHING re-posted."""
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="announced",
        board_message_id=42,
        topic_thread_id=7,
    )
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=42)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    await svc.ensure_send_surface(5)

    bot.send_rich_message.assert_not_awaited()
    repo.set_board_message_id.assert_not_awaited()
