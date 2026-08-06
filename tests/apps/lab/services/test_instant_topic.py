"""The 📂 press answers now; the anchor lands behind it (fix-3 §4.16, item q).

Live: the press ran createForumTopic → passport post → pin → persist → repaint
inline, so the operator watched a spinner for the whole chain — and when the
passport post threw (the §4.4 crash), the topic was created but never bound, and
the next press built ANOTHER one.

Now the press does the two things it must (create + bind) and returns; the
anchor is a supervised background task, re-attempted by the watchman sweep.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError

from apps.lab.config import LabConfig
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_send_watchman import (
    LabSendWatchmanService,
    drain_pending_anchor_tasks,
)
from libs.flows.delivered_refs import DeliveredRefsRepo
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import one_room
from tests.apps.lab.services.conftest import _instant

LAB_ID = 7
GROUP_ID = -1001234567890


@pytest.fixture
def registry() -> dict[int, LabConfig]:
    return {LAB_ID: LabConfig(lab_id=LAB_ID, name="Lab", rooms=one_room(GROUP_ID))}


def _board(
    registry: dict[int, LabConfig], repo: LabRepository, bot: Bot, topics: TopicService
) -> BoardService:
    return BoardService(
        repo=repo,
        topic_service=topics,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        delivered=AsyncMock(spec=DeliveredRefsRepo),
    )


def _repo_for(send: LabSend) -> AsyncMock:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = send
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, "X")
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.closed_at.return_value = None
    repo.has_event.return_value = False
    return repo


async def test_the_press_binds_the_topic_and_returns_before_the_anchor(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = _repo_for(
        make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=None)
    )
    # The background anchor re-reads the row the press just bound.
    repo.get.side_effect = [
        make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=None),
        make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=33),
    ]
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=70)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 33

    thread_id = await _board(registry, repo, bot, topics).open_topic(5, operator_id=111)

    assert thread_id == 33
    repo.set_topic_thread.assert_awaited_once()  # bound BEFORE the heavy post
    bot.send_rich_message.assert_not_awaited()  # the anchor has not run yet
    await drain_pending_anchor_tasks()
    bot.send_rich_message.assert_awaited_once()
    bot.pin_chat_message.assert_awaited_once()
    repo.set_header_message_id.assert_awaited_once_with(5, 70)


async def test_an_anchor_that_throws_never_reaches_the_presser(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # The §4.4 crash class: the press must still answer, and the topic must
    # stay bound so the sweep can finish the job instead of building a twin.
    repo = _repo_for(
        make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=None)
    )
    repo.get.side_effect = [
        make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=None),
        make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=33),
    ]
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.side_effect = TelegramNetworkError(
        method=None,  # type: ignore[arg-type]
        message="down",
    )
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 33

    thread_id = await _board(registry, repo, bot, topics).open_topic(5, operator_id=111)
    await drain_pending_anchor_tasks()

    assert thread_id == 33
    repo.set_topic_thread.assert_awaited_once()
    repo.set_header_message_id.assert_not_awaited()


async def test_the_anchor_is_never_posted_twice(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    send = make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=33)
    repo = _repo_for(send)
    repo.read_snapshot.return_value = build_initial_snapshot(
        LabProgram.SURROGATE, "X"
    ).model_copy(update={"header_message_id": 70})
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)

    await _board(registry, repo, bot, topics).ensure_topic_anchor(5)

    bot.send_rich_message.assert_not_awaited()
    repo.set_header_message_id.assert_not_awaited()


async def test_the_sweep_re_attempts_an_anchorless_topic(
    make_lab_send: Callable[..., LabSend],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.pending_surface_sends.return_value = []
    row = MagicMock(id=5, created_at=datetime.now(UTC) - timedelta(minutes=3))
    repo.pending_anchor_sends.return_value = [row]
    repo.read_snapshot.return_value = build_initial_snapshot(
        LabProgram.SURROGATE, "X"
    ).model_copy(update={"header_message_id": 70})  # the retry landed
    ensure_anchor = AsyncMock()
    watchman = LabSendWatchmanService(repo, AsyncMock(), ensure_anchor=ensure_anchor)

    await watchman.run_sweep_once()

    ensure_anchor.assert_awaited_once_with(5)


async def test_a_topic_stuck_without_its_anchor_pages_once(
    make_lab_send: Callable[..., LabSend],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.pending_surface_sends.return_value = []
    row = MagicMock(id=5, created_at=datetime.now(UTC) - timedelta(minutes=30))
    repo.pending_anchor_sends.return_value = [row]
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, "X")
    watchman = LabSendWatchmanService(repo, AsyncMock(), ensure_anchor=AsyncMock())

    with structlog.testing.capture_logs() as first:
        await watchman.run_sweep_once()
    with structlog.testing.capture_logs() as second:
        await watchman.run_sweep_once()

    assert any(e["event"] == "lab_topic_anchor_stuck" for e in first)
    assert not any(
        e["event"] == "lab_topic_anchor_stuck" and e["log_level"] == "error"
        for e in second
    )


async def test_two_concurrent_anchor_attempts_pin_one_card(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    """Post-work (reviewer finding 3): the press-fired attempt and a watchman
    tick can overlap — the per-send lock makes read-then-post atomic, so the
    slow first poster never lets the second one also see «no anchor yet»."""
    send = make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=33)
    repo = _repo_for(send)
    header: dict[str, int | None] = {"mid": None}

    async def _read(send_id: int) -> Any:
        del send_id
        return build_initial_snapshot(LabProgram.SURROGATE, "X").model_copy(
            update={"header_message_id": header["mid"]}
        )

    async def _set_header(send_id: int, message_id: int) -> None:
        del send_id
        header["mid"] = message_id

    repo.read_snapshot.side_effect = _read
    repo.set_header_message_id.side_effect = _set_header
    bot = AsyncMock(spec=Bot)

    async def _slow_send(*args: Any, **kwargs: Any) -> Any:
        await asyncio.sleep(0.02)  # long enough for the rival to run its read
        return MagicMock(message_id=71)

    bot.send_rich_message.side_effect = _slow_send
    topics = AsyncMock(spec=TopicService)
    board = _board(registry, repo, bot, topics)

    await asyncio.gather(board.ensure_topic_anchor(5), board.ensure_topic_anchor(5))

    assert bot.send_rich_message.await_count == 1  # ONE pinned card, ever
    repo.set_header_message_id.assert_awaited_once()
