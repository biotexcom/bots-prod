"""SendService.cancel_send (1d №6 infra): idempotent, loud, per-reason board
caption — the close write half.

T33 took the RESCHEDULE arm out of this file. A reschedule no longer touches any
surface at all: the replacement round adopts her card and her topic, so there is
no delete, no tombstone and no closed title to assert. That half lives in
`test_reschedule_reuse.py`; what stays here is the reasoned close.

2026-08-07: the tombstone stopped being a single direct edit and now rides
`_sync_cards`, the same seam every other terminal state uses, so the card is
painted from the row READ BACK after `mark_cancelled` rather than from a locally
re-stamped copy. Every repo mock here therefore has to answer `get` the way
production does — cancelled once the transition has landed. The every-room half
of that change lives in `test_cancel_in_both_rooms.py`.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from itertools import chain, repeat
from unittest.mock import AsyncMock

import structlog
from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.send_service import SendService
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import one_room, rich_text
from tests.apps.lab.services.conftest import _instant

LAB_ID = 7
GROUP_ID = -1001234567890


def _registry() -> dict[int, LabConfig]:
    return {
        LAB_ID: LabConfig(
            lab_id=LAB_ID,
            name="Lab",
            rooms=one_room(GROUP_ID),
        )
    }


def _reads_then_cancelled(
    make_lab_send: Callable[..., LabSend], *, board_message_id: int
) -> chain[LabSend]:
    """What `repo.get` answers across one cancel: the pre-flight row once, then
    the post-transition row for EVERY later read. Deliberately not an exact
    count (post-work review): the real contract is only that reads AFTER the
    transition see the flipped status — an exact list broke five tests on any
    harmless extra read, with a StopAsyncIteration instead of a meaningful
    failure."""
    kwargs = {"send_id": 5, "lab_id": LAB_ID, "board_message_id": board_message_id}
    return chain(
        [make_lab_send(**kwargs, status="announced")],
        repeat(make_lab_send(**kwargs, status="cancelled")),
    )


def _service(repo: LabRepository, bot: Bot, topics: TopicService) -> SendService:
    return SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=_registry(),
        topic_service=topics,
    )


async def test_cancel_send_closed_by_manager_marks_and_repaints(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # T33: "closed_by_manager" (a terminal close) is the ONLY reason that
    # tombstones the card — a reschedule leaves every surface standing for its
    # replacement round to adopt (test_reschedule_reuse.py).
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.get.side_effect = _reads_then_cancelled(make_lab_send, board_message_id=100)
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    svc = _service(repo, bot, topics)

    await svc.cancel_send(5, reason="closed_by_manager")

    repo.mark_cancelled.assert_awaited_once_with(
        5, reason="closed_by_manager", created_by=0
    )
    kwargs = bot.edit_message_text.await_args.kwargs
    assert kwargs["chat_id"] == GROUP_ID
    assert kwargs["message_id"] == 100
    # queue №10: the tombstone is a block tree, so the word is read out of it.
    assert "Bekor qilindi" in rich_text(kwargs["rich_message"])
    # No pressable button survives. Through the seam that is an EMPTY keyboard
    # rather than the old `None` — `card_keyboard` returns no rows for a terminal
    # status, which is exactly what mark_no_show, the other terminal state, has
    # always sent. Both clear the buttons; the assertion is on what the operator
    # sees, not on which of the two shapes carried it.
    assert not kwargs["reply_markup"].inline_keyboard
    # queue №10 took the card off the HTML boundary: a rich message has no
    # parse_mode at all, and a `<b>` in it would render as three characters.
    assert kwargs.get("parse_mode") is None
    bot.delete_messages.assert_not_awaited()


async def test_cancel_send_close_reason_caption(
    make_lab_send: Callable[..., LabSend],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.get.side_effect = _reads_then_cancelled(make_lab_send, board_message_id=100)
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    await svc.cancel_send(5, reason="closed_by_manager")

    tree = bot.edit_message_text.await_args.kwargs["rich_message"]
    assert "Bekor qilindi" in rich_text(tree)


async def test_cancel_send_idempotent(
    make_lab_send: Callable[..., LabSend],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.get.return_value = make_lab_send(send_id=5, lab_id=LAB_ID, status="cancelled")
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    with structlog.testing.capture_logs() as logs:
        await svc.cancel_send(5, reason="rescheduled")  # no-op, no crash

    repo.mark_cancelled.assert_not_awaited()
    bot.edit_message_text.assert_not_awaited()
    assert any(e["event"] == "lab_send_cancel_noop" for e in logs)


async def test_cancel_keeps_the_live_topic_and_tails_it(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """lab-one §4.1 + T43: a close never kills the room — the title gains the
    closing glyph and the topic simply accumulates (the sweep is gone)."""
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    # The pre-flight read sees the live row; every read after the transition
    # (the rename's, the seam's) sees the flipped status.
    repo.get.side_effect = chain(
        [make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=42)],
        repeat(
            make_lab_send(
                send_id=5, lab_id=LAB_ID, status="cancelled", topic_thread_id=42
            )
        ),
    )
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    svc = _service(repo, bot, topics)

    await svc.cancel_send(5, reason="closed_by_manager")

    topics.delete_topic.assert_not_awaited()
    topics.forget_thread.assert_not_awaited()
    repo.mark_topic_swept.assert_not_awaited()
    assert bot.edit_forum_topic.await_args.kwargs["name"].startswith("❌")


async def test_closed_by_manager_still_tombstones_the_card(
    make_lab_send: Callable[..., LabSend],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.get.side_effect = _reads_then_cancelled(make_lab_send, board_message_id=42)
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    await svc.cancel_send(5, reason="closed_by_manager")

    bot.delete_messages.assert_not_awaited()


async def test_tombstone_fallback_close_date_is_tashkent(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # timezone.md #1: closed_at None → the tombstone falls back to the
    # created day IN TASHKENT (an early-morning cancel must not show the
    # previous UTC day).
    send = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=100
    ).model_copy(update={"created_at": datetime(2026, 6, 11, 21, 0, tzinfo=UTC)})
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    cancelled = send.model_copy(update={"status": "cancelled"})
    repo.get.side_effect = chain([send], repeat(cancelled))
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    await svc.cancel_send(5, reason="closed_by_manager")

    cap = rich_text(bot.edit_message_text.await_args.kwargs["rich_message"])
    assert "12" in cap  # 2026-06-12 in Tashkent
    assert "11" not in cap
