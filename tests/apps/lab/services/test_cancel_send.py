"""SendService.cancel_send (1d №6 infra): idempotent, loud, per-reason board
caption, live-topic delete — the reschedule/close write half."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)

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


def _service(repo: LabRepository, bot: Bot, topics: TopicService) -> SendService:
    return SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=_registry(),
        topic_service=topics,
        bot=bot,
    )


async def test_cancel_send_closed_by_manager_marks_and_repaints(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # F2-35: only "closed_by_manager" (a terminal close, no replacement card)
    # still tombstones the card in place — "rescheduled" deletes it instead
    # (test_reschedule_deletes_the_old_board_card below).
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=100
    )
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
    assert kwargs["reply_markup"] is None  # keyboard removed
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
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=100
    )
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
    """lab-one §4.1: a close no longer kills the room on the spot — the title
    gains the closing glyph and the 5h/48h sweep removes it later."""
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    # get() is called twice: the pre-flight read, then the post-transition
    # read the rename paints from — so the second sees the flipped status.
    repo.get.side_effect = [
        make_lab_send(send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=42),
        make_lab_send(send_id=5, lab_id=LAB_ID, status="cancelled", topic_thread_id=42),
    ]
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    svc = _service(repo, bot, topics)

    await svc.cancel_send(5, reason="rescheduled")

    topics.delete_topic.assert_not_awaited()
    topics.forget_thread.assert_not_awaited()
    repo.mark_topic_swept.assert_not_awaited()
    assert bot.edit_forum_topic.await_args.kwargs["name"].startswith("📅")


async def test_cancel_reason_survives_a_later_repaint(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """A repaint AFTER the close (a transfer, a corrected name) reads the
    persisted reason, so 📅 never silently downgrades to ❌."""
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="cancelled", topic_thread_id=42
    )
    repo.closed_at.return_value = None
    repo.cancel_reason.return_value = "rescheduled"
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    await svc.repaint_identity(5)

    assert bot.edit_forum_topic.await_args.kwargs["name"].startswith("📅")


async def test_reschedule_deletes_the_old_board_card(
    make_lab_send: Callable[..., LabSend],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=42
    )
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    await svc.cancel_send(5, reason="rescheduled")

    bot.delete_messages.assert_awaited_once_with(GROUP_ID, [42])


async def test_closed_by_manager_still_tombstones_the_card(
    make_lab_send: Callable[..., LabSend],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=42
    )
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    await svc.cancel_send(5, reason="closed_by_manager")

    bot.delete_messages.assert_not_awaited()


@pytest.mark.parametrize(
    "transient",
    [
        TelegramForbiddenError(method=MagicMock(), message="kicked"),
        TelegramNetworkError(method=MagicMock(), message="connection reset"),
        TelegramRetryAfter(method=MagicMock(), message="flood", retry_after=5),
        TelegramServerError(method=MagicMock(), message="500"),
    ],
    ids=["forbidden", "network", "retry_after", "server"],
)
async def test_reschedule_card_delete_transient_never_fails_the_cancel(
    make_lab_send: Callable[..., LabSend],
    transient: Exception,
) -> None:
    # error-handling.md §5: the card delete runs AFTER mark_cancelled committed
    # and the caller (reschedule tool) creates the REPLACEMENT send right
    # after — a Telegram transient here must degrade (stale card is cosmetic,
    # a lost replacement is not). All 4 added types pinned (cf. edfba072 —
    # BadRequest/Forbidden alone is the proven-too-narrow set).
    repo = AsyncMock(spec=LabRepository)
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    repo.came_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=100
    )
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.delete_messages.side_effect = transient
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    with structlog.testing.capture_logs() as logs:
        await svc.cancel_send(5, reason="rescheduled")  # must NOT raise

    repo.mark_cancelled.assert_awaited_once()
    assert any(e["event"] == "lab_board_card_delete_failed" for e in logs)
    # the success event must NOT fire when the delete failed
    assert not any(e["event"] == "lab_board_card_deleted_on_reschedule" for e in logs)
    # best-effort tombstone: the stale card must lose its live keyboard so a
    # press cannot resurrect a CANCELLED row (card_ops suppresses edit errors)
    kwargs = bot.edit_message_text.await_args.kwargs
    assert kwargs["reply_markup"] is None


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
    repo.get.return_value = send
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    await svc.cancel_send(5, reason="closed_by_manager")

    cap = rich_text(bot.edit_message_text.await_args.kwargs["rich_message"])
    assert "12" in cap  # 2026-06-12 in Tashkent
    assert "11" not in cap
