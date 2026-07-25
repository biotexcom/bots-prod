"""SendService — create_send + came/no_show transitions."""

from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import date
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramRetryAfter,
)

from apps.lab.config import LabConfig
from apps.lab.features.board.render import force_uz, topic_title
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.send_service import SendService, drain_pending_anchor_tasks
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.services.conftest import _instant

LAB_ID = 7
GROUP_ID = -1001234567890
BOARD_TOPIC_ID = 2


@pytest.fixture
def registry() -> dict[int, LabConfig]:
    return {
        LAB_ID: LabConfig(
            lab_id=LAB_ID,
            name="Lab",
            group_id=GROUP_ID,
        )
    }


def _service(
    registry: dict[int, LabConfig],
    repo: LabRepository,
    bot: Bot,
    topics: TopicService,
) -> SendService:
    return SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        topic_service=topics,
    )


async def test_create_send_posts_board_photo(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    # The just-INSERTED row: no board card yet, and it carries the passport
    # file_id create_send was called with (ensure_send_surface reads the ROW —
    # the resume caller has no argument to read from).
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="announced",
        board_message_id=None,
        passport_file_id="pX",
    )
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=42)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    sid = await svc.create_send(
        lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="pX"
    )

    assert sid == 5
    repo.create_send.assert_awaited_once()
    kwargs = bot.send_photo.await_args.kwargs
    assert kwargs["chat_id"] == GROUP_ID
    # item 13: board posts to General → wire-correct message_thread_id=None
    # (thread 1 is a myth the real API rejects; F-2A-1).
    assert kwargs["message_thread_id"] is None
    assert kwargs["photo"] == "pX"
    repo.set_board_message_id.assert_awaited_once_with(5, 42)


async def test_board_card_post_rides_the_sender(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # A 429 on the board-card photo post must be absorbed by the sender and
    # retried transparently, never raised into create_send.
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    # The just-INSERTED row: no board card yet, and it carries the passport
    # file_id create_send was called with (ensure_send_surface reads the ROW —
    # the resume caller has no argument to read from).
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="announced",
        board_message_id=None,
        passport_file_id="pX",
    )
    bot = AsyncMock(spec=Bot)
    bot.send_photo.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=1),  # type: ignore[arg-type]
        MagicMock(message_id=77),
    ]
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    sid = await svc.create_send(
        lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="pX"
    )

    assert sid == 5
    assert bot.send_photo.await_count == 2
    repo.set_board_message_id.assert_awaited_once_with(5, 77)


async def test_create_send_eager_topic_greens_button(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # item 6: create_send eagerly makes the personal topic and greens the board 📂
    # immediately; the heavy passport-card body is deferred to a f&f anchor.
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    # The just-INSERTED row: no board card yet, and it carries the passport
    # file_id create_send was called with (ensure_send_surface reads the ROW —
    # the resume caller has no argument to read from).
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="announced",
        board_message_id=None,
        passport_file_id="pX",
    )
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=42)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 77
    board = AsyncMock(spec=BoardService)

    svc = SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        topic_service=topics,
        board=board,
    )
    sid = await svc.create_send(
        lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="pX"
    )
    await drain_pending_anchor_tasks()

    assert sid == 5
    repo.set_topic_thread.assert_awaited_once_with(5, 77, restored=False, created_by=0)
    board.post_topic_anchor.assert_awaited_once()  # heavy body deferred
    # the board 📂 greened: a URL Mavzu button now sits on the ANNOUNCED card
    kb = bot.edit_message_reply_markup.await_args.kwargs["reply_markup"]
    flat = [b for row in kb.inline_keyboard for b in row]
    assert any(b.url is not None and b.style == "success" for b in flat)


async def test_create_send_eager_failure_falls_back(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # item 6: an eager createForumTopic failure NEVER fails the send — the card
    # keeps its lazy 🔵 callback Mavzu (first 📂 press rebuilds via open_topic).
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="announced",
        board_message_id=None,
        passport_file_id="pX",
    )
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=42)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.side_effect = TelegramBadRequest(
        method=MagicMock(), message="not enough rights to manage topics"
    )
    board = AsyncMock(spec=BoardService)

    svc = SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        topic_service=topics,
        board=board,
    )
    with structlog.testing.capture_logs() as logs:
        sid = await svc.create_send(
            lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="pX"
        )
    await drain_pending_anchor_tasks()

    assert sid == 5
    assert any(e["event"] == "lab_topic_eager_failed" for e in logs)
    board.post_topic_anchor.assert_not_awaited()  # anchor never launched
    bot.edit_message_reply_markup.assert_not_awaited()  # no green repaint
    # the initial board card carries the blue callback Mavzu (rebuild-on-press)
    force_uz()
    kb = bot.send_photo.await_args.kwargs["reply_markup"]
    flat = [b for row in kb.inline_keyboard for b in row]
    mavzu = next(b for b in flat if b.text == BoardTemplates.topic())
    assert mavzu.url is None and mavzu.callback_data is not None


async def test_create_send_eager_network_error_falls_back(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # The docstring's contract: the send NEVER fails on eager-create — including
    # the transient class (network blip / 5xx). An escape here would fail the
    # producer's whole send_to_lab call AFTER the send committed (divergence +
    # a retried duplicate send).
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(send_id=5, lab_id=LAB_ID, status="announced")
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=42)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.side_effect = TelegramNetworkError(
        method=MagicMock(), message="connection reset"
    )
    board = AsyncMock(spec=BoardService)

    svc = SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        topic_service=topics,
        board=board,
    )
    with structlog.testing.capture_logs() as logs:
        sid = await svc.create_send(
            lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="pX"
        )
    await drain_pending_anchor_tasks()

    assert sid == 5  # the send survived
    assert any(e["event"] == "lab_topic_eager_failed" for e in logs)
    board.post_topic_anchor.assert_not_awaited()


async def test_create_send_green_repaint_failure_is_logged_not_raised(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # The best-effort green repaint degrades to the on-press self-heal, but
    # NEVER silently: a malformed keyboard would otherwise hide forever behind
    # a different render path.
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(send_id=5, lab_id=LAB_ID, status="announced")
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=42)
    bot.edit_message_reply_markup.side_effect = TelegramBadRequest(
        method=MagicMock(), message="reply markup is invalid"
    )
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 77
    board = AsyncMock(spec=BoardService)

    svc = SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        topic_service=topics,
        board=board,
    )
    with structlog.testing.capture_logs() as logs:
        sid = await svc.create_send(
            lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="pX"
        )
    await drain_pending_anchor_tasks()

    assert sid == 5  # create_send survived the repaint failure
    board.post_topic_anchor.assert_awaited_once()  # anchor unaffected
    assert any(e["event"] == "lab_board_green_repaint_failed" for e in logs)


async def test_create_send_logs_started_and_completed(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(send_id=5, lab_id=LAB_ID, status="announced")
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=42)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    with structlog.testing.capture_logs() as logs:
        await svc.create_send(
            lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="pX"
        )
    events = {entry["event"] for entry in logs}
    assert "lab_send_created_started" in events
    assert "lab_send_created_completed" in events


async def test_mark_came_edits_board_card(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=None,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    await svc.mark_came(5, operator_id=111)

    repo.mark_came.assert_awaited_once_with(5, created_by=111)
    # one edit carries both caption AND keyboard (a markup-less caption edit
    # would strip the buttons)
    bot.edit_message_caption.assert_awaited_once()
    assert bot.edit_message_caption.call_args.kwargs["reply_markup"] is not None
    topics.delete_topic.assert_not_awaited()


async def test_mark_came_syncs_existing_topic(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    send = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=88,
    )
    repo.get.return_value = send
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, "X")
    repo.manager_pseudonym.return_value = "Aynura"
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    await svc.mark_came(5, operator_id=111)

    bot.edit_forum_topic.assert_awaited_once()
    # Pin the TITLE value, not just the call — a regression sending the stale date
    # or dropping the (Manager) suffix would otherwise be invisible.
    assert bot.edit_forum_topic.await_args.kwargs["name"] == topic_title(
        send, passport_name="X", manager="Aynura", collected=False
    )


async def test_mark_came_topic_rename_graceful_when_topic_swept(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # error-handling.md §5: the topic may be swept between fetch and edit. The DB
    # transition already landed, so a lost title repaint must NOT propagate.
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=88,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, "X")
    repo.manager_pseudonym.return_value = "Aynura"
    bot = AsyncMock(spec=Bot)
    bot.edit_forum_topic.side_effect = TelegramNotFound(
        method=MagicMock(), message="Bad Request: message thread not found"
    )
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    await svc.mark_came(5, operator_id=111)  # must not raise

    bot.edit_forum_topic.assert_awaited_once()


async def test_mark_no_show_deletes_live_topic(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="no_show",
        board_message_id=42,
        topic_thread_id=88,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.has_event.return_value = True
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    topics.delete_topic.return_value = True

    svc = _service(registry, repo, bot, topics)
    await svc.mark_no_show(5, operator_id=111)

    repo.mark_no_show.assert_awaited_once_with(5, created_by=111)
    topics.delete_topic.assert_awaited_once_with(group_id=GROUP_ID, thread_id=88)
    repo.mark_topic_swept.assert_awaited_once_with(5)


async def test_mark_no_show_no_topic_no_delete(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="no_show",
        board_message_id=42,
        topic_thread_id=None,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.has_event.return_value = False
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    await svc.mark_no_show(5, operator_id=111)

    topics.delete_topic.assert_not_awaited()
    repo.mark_topic_swept.assert_not_awaited()


async def test_mark_no_show_delete_failure_keeps_topic_mark_but_shows_no_button(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # When the immediate topic delete FAILS (bot kicked / lost rights), the mark
    # is kept: no forget_thread, no mark_topic_swept — but the card NEVER shows
    # a recreate button on a closed send (F2-40's unconditional contract; the
    # append-only topic_created event can no longer force it True, closing the
    # reproduced thread-442 bug where a stale event outlived a successful sweep).
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="no_show",
        board_message_id=42,
        topic_thread_id=88,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.has_event.return_value = True
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    topics.delete_topic.return_value = False  # delete failed

    svc = _service(registry, repo, bot, topics)
    await svc.mark_no_show(5, operator_id=111)

    topics.delete_topic.assert_awaited_once_with(group_id=GROUP_ID, thread_id=88)
    topics.forget_thread.assert_not_awaited()
    repo.mark_topic_swept.assert_not_awaited()
    # card re-rendered (caption + keyboard in one edit) with NO topic button
    kwargs = bot.edit_message_caption.await_args.kwargs
    assert kwargs["reply_markup"].inline_keyboard == []


@pytest.mark.asyncio(loop_scope="session")
async def test_create_send_writes_initial_snapshot(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    from apps.lab.features.board.panels import panel_items

    repo = LabRepository(db_pool)
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=99)
    registry = {
        1: LabConfig(
            lab_id=1,
            name="Lab",
            group_id=GROUP_ID,
        )
    }
    svc = SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        topic_service=AsyncMock(spec=TopicService),
    )
    sid = await svc.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        passport_name="Rahmonova M.",
    )
    snap = await repo.read_snapshot(sid)
    assert snap.passport_name == "Rahmonova M."
    assert len(snap.slots) == len(panel_items(LabProgram.DONOR))


async def test_create_send_forwards_contact_link_fields(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # 1c §4.10 / mig lab/003: the producer's dispatch carries the contact link.
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 6
    repo.get.return_value = make_lab_send(send_id=6, lab_id=LAB_ID)
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=43)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    await svc.create_send(
        lab_id=LAB_ID,
        program=LabProgram.SURROGATE,
        passport_file_id="pX",
        passport_name="KARIMOVA AZIZA",
        contact_id=101,
        appointment_date=date(2026, 7, 10),
        note_uz="och qoringa keling",
    )
    kwargs = repo.create_send.await_args.kwargs
    assert kwargs["contact_id"] == 101
    assert kwargs["appointment_date"] == date(2026, 7, 10)
    assert kwargs["note_uz"] == "och qoringa keling"


async def test_create_send_unchanged_call_still_works(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # Existing callers pass no new args — params must default.
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 7
    repo.get.return_value = make_lab_send(send_id=7, lab_id=LAB_ID)
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=44)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    sid = await svc.create_send(
        lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="pX"
    )
    assert sid == 7


# ---- 1d №6: cancel_send (reschedule re-dispatch / reasoned close) -----------


async def test_cancel_send_idempotent_when_already_cancelled(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # A double reschedule/close (brain retry, concurrent operator) must NOT
    # re-run the DB transition, topic delete, or board repaint.
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="cancelled", board_message_id=42
    )
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    svc = _service(registry, repo, bot, topics)

    await svc.cancel_send(5, reason="rescheduled")

    repo.mark_cancelled.assert_not_awaited()
    bot.edit_message_caption.assert_not_awaited()
    topics.delete_topic.assert_not_awaited()


async def test_cancel_send_reschedule_shows_rescheduled_word(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="announced",
        board_message_id=42,
        topic_thread_id=88,
    )
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    topics.delete_topic.return_value = True
    svc = _service(registry, repo, bot, topics)

    await svc.cancel_send(5, reason="rescheduled")

    repo.mark_cancelled.assert_awaited_once_with(5, reason="rescheduled", created_by=0)
    topics.delete_topic.assert_awaited_once_with(group_id=GROUP_ID, thread_id=88)
    repo.mark_topic_swept.assert_awaited_once_with(5)
    force_uz()
    caption = bot.edit_message_caption.call_args.kwargs["caption"]
    assert BoardTemplates.cancelled_rescheduled() in caption
    assert BoardTemplates.cancelled_by_manager() not in caption


async def test_cancel_send_reasoned_close_shows_by_manager_word(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # Any reason other than "rescheduled" flips the board to «cancelled by
    # manager» — an inverted branch would mislabel the operator-facing card.
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=42
    )
    repo.closed_at.return_value = None
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    svc = _service(registry, repo, bot, topics)

    await svc.cancel_send(5, reason="reasoned_close")

    repo.mark_cancelled.assert_awaited_once_with(
        5, reason="reasoned_close", created_by=0
    )
    force_uz()
    caption = bot.edit_message_caption.call_args.kwargs["caption"]
    assert BoardTemplates.cancelled_by_manager() in caption
    assert BoardTemplates.cancelled_rescheduled() not in caption


# ---- 1d Task 7: CandidateLabSink wiring (frozen clock — drift-lock #16) -----

_TODAY = date(2026, 7, 6)


def _frozen_clock() -> AbstractContextManager[MagicMock]:
    from unittest.mock import patch

    return patch("apps.lab.services.send_service.business_today", return_value=_TODAY)


def _sink_service(
    registry: dict[int, LabConfig],
    repo: LabRepository,
    sink: AsyncMock,
) -> SendService:
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    return SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        topic_service=topics,
        sink=sink,
    )


async def test_mark_came_calls_sink(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", contact_id=101
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    sink = AsyncMock()
    svc = _sink_service(registry, repo, sink)

    with _frozen_clock():
        await svc.mark_came(5, operator_id=9)

    sink.lab_came.assert_awaited_once_with(contact_id=101, send_id=5, came_on=_TODAY)


async def test_mark_no_show_calls_sink(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="no_show", contact_id=101
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.has_event.return_value = False
    repo.closed_at.return_value = None
    sink = AsyncMock()
    svc = _sink_service(registry, repo, sink)

    with _frozen_clock():
        await svc.mark_no_show(5, operator_id=9)

    sink.lab_no_show.assert_awaited_once_with(contact_id=101, send_id=5, on_date=_TODAY)


async def test_null_contact_skips_sink(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # A pre-1c send has no linked girl — nothing to report back.
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", contact_id=None
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    sink = AsyncMock()
    svc = _sink_service(registry, repo, sink)

    with _frozen_clock():
        await svc.mark_came(5, operator_id=9)

    sink.lab_came.assert_not_awaited()


async def test_sink_failure_never_breaks_lab_ui(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # §D-5.1 accepted residual: the milestone is replayable from lab_events —
    # a sink outage pages the topic but leaves the operator flow intact.
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", contact_id=101
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    sink = AsyncMock()
    sink.lab_came.side_effect = RuntimeError("potential db down")
    svc = _sink_service(registry, repo, sink)

    with (
        _frozen_clock(),
        structlog.testing.capture_logs() as logs,
    ):
        await svc.mark_came(5, operator_id=9)  # must not raise

    assert any(
        e["event"] == "lab_sink_write_failed" and e["log_level"] == "error"
        for e in logs
    )


async def test_send_service_without_sink_still_works(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", contact_id=101
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    svc = SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        topic_service=topics,
    )
    with _frozen_clock():
        await svc.mark_came(5, operator_id=9)  # sink=None default — no crash
