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
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import SendMessage

from apps.lab.config import LabConfig
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.send_service import SendService
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

LAB_ID = 1
GROUP_ID = -100_1


async def _instant(_s: float) -> None:
    return None


def _registry() -> dict[int, LabConfig]:
    return {LAB_ID: LabConfig(lab_id=LAB_ID, name="Lab", group_id=GROUP_ID)}


def _service(repo: LabRepository, bot: Bot, topics: TopicService) -> SendService:
    return SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=_registry(),
        topic_service=topics,
    )


async def test_half_send_is_resumable(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """F2-28 live shape: a board-card crash after the DB commit left
    «пол-отправки»; ensure_send_surface fills ONLY the gap."""
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    # the send row exists but never got its board card
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=None
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    bot = AsyncMock(spec=Bot)
    bot.send_photo.side_effect = TelegramBadRequest(
        method=SendMessage(chat_id=1, text="x"),
        message="can't use file of type Document as Photo",
    )
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    with pytest.raises(TelegramBadRequest):
        await svc.create_send(
            lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="photo_1"
        )
    repo.set_board_message_id.assert_not_awaited()  # the half-send

    bot.send_photo.side_effect = None
    bot.send_photo.return_value = MagicMock(message_id=44)

    await svc.ensure_send_surface(5)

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
    bot.send_photo.return_value = MagicMock(message_id=42)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    await svc.ensure_send_surface(5)

    bot.send_photo.assert_not_awaited()
    repo.set_board_message_id.assert_not_awaited()


# ---- post-work mutation gap: the SECOND resume gate (eager topic) -------------


async def test_existing_topic_skips_eager_create(
    make_lab_send: Callable[..., LabSend],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F2-27: a resume with the topic half ALREADY posted must not re-attempt
    eager topic creation — the `topic_thread_id is None` gate is the invariant
    (proven missing: deleting the gate kept the whole lab suite green)."""
    eager = AsyncMock()
    monkeypatch.setattr(SendService, "_maybe_eager_topic", eager)
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="announced",
        board_message_id=100,
        topic_thread_id=55,
    )
    svc = _service(repo, AsyncMock(spec=Bot), AsyncMock(spec=TopicService))

    await svc.ensure_send_surface(5)

    eager.assert_not_awaited()


async def test_missing_topic_attempts_eager_create_with_board_mid(
    make_lab_send: Callable[..., LabSend],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The complement: board card posted, topic half missing → the eager
    create IS attempted and receives the REAL board message id."""
    eager = AsyncMock()
    monkeypatch.setattr(SendService, "_maybe_eager_topic", eager)
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="announced",
        board_message_id=100,
        topic_thread_id=None,
    )
    svc = _service(repo, AsyncMock(spec=Bot), AsyncMock(spec=TopicService))

    await svc.ensure_send_surface(5)

    eager.assert_awaited_once()
    assert eager.await_args is not None
    assert eager.await_args.kwargs["board_message_id"] == 100
