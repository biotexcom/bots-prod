"""SendService — create_send + came/no_show transitions."""

import asyncio
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramNetworkError,
    TelegramNotFound,
    TelegramRetryAfter,
)

from apps.lab.config import LabConfig
from apps.lab.features.board.panels import panel_items
from apps.lab.features.board.render import (
    PROGRAM_TOPIC_ICON,
    force_lang,
    topic_title,
)
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import FileVerdict, LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import (
    FileTrail,
    LabSnapshot,
    build_initial_snapshot,
)
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_send_watchman import drain_pending_surface_tasks
from apps.lab.services.send_service import SendService, SurfaceDeps
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import one_room, rich_groups, rich_rows, rich_text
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
            rooms=one_room(GROUP_ID),
        )
    }


def _service(
    registry: dict[int, LabConfig],
    repo: LabRepository,
    bot: Bot,
    topics: TopicService,
    *,
    board: BoardService | None = None,
) -> SendService:
    return SendService(
        repo=repo,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        topic_service=topics,
        surfaces=SurfaceDeps(board=board),
    )


async def test_create_send_posts_board_photo(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=42)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    sid = await svc.create_send(
        lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="pX"
    )
    await drain_pending_surface_tasks()  # F2-29: the post is now backgrounded

    assert sid == 5
    repo.create_send.assert_awaited_once()
    kwargs = bot.send_rich_message.await_args.kwargs
    assert kwargs["chat_id"] == GROUP_ID
    # item 13: board posts to General → wire-correct message_thread_id=None
    # (thread 1 is a myth the real API rejects; F-2A-1).
    assert kwargs["message_thread_id"] is None
    # queue №10: the passport rides INSIDE the tree as its first block, so
    # there is no `photo` kwarg — `test_rich_card.py` owns that placement.
    assert "photo" not in kwargs
    repo.set_board_message_id.assert_awaited_once_with(5, 42)


async def test_board_card_post_rides_the_sender(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # A 429 on the board-card photo post must be absorbed by the sender and
    # retried transparently, never raised into create_send.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=1),  # type: ignore[arg-type]
        MagicMock(message_id=77),
    ]
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    sid = await svc.create_send(
        lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="pX"
    )
    await drain_pending_surface_tasks()  # F2-29: the post is now backgrounded

    assert sid == 5
    assert bot.send_rich_message.await_count == 2
    repo.set_board_message_id.assert_awaited_once_with(5, 77)


async def test_create_send_returns_before_the_surface_post_lands(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # F2-29: the manager's confirm never waits on the board-card POST — a
    # network blip/hang during send_photo must not block create_send.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=None
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    hangs = asyncio.Event()

    async def _never_returns(*_a: object, **_k: object) -> MagicMock:
        await hangs.wait()
        return MagicMock(message_id=1)

    bot.send_rich_message.side_effect = _never_returns
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    send_id = await asyncio.wait_for(
        svc.create_send(
            lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="p1"
        ),
        timeout=1.0,
    )

    assert send_id == 5  # returned WITHOUT waiting for the hung send_photo
    hangs.set()  # release the background task so the test can drain it cleanly
    await drain_pending_surface_tasks()


async def test_create_send_never_creates_a_topic(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # F2-32: eager topic-at-send is retired — create_send posts ONLY the board
    # card; the personal topic is created lazily by one of the 3 triggers
    # (Keldi / first delivered question / the blue Mavzu button).
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="announced",
        board_message_id=None,
        passport_file_id="pX",
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=42)
    topics = AsyncMock(spec=TopicService)
    board = AsyncMock(spec=BoardService)

    svc = _service(registry, repo, bot, topics, board=board)
    sid = await svc.create_send(
        lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="pX"
    )
    await drain_pending_surface_tasks()  # F2-29: the post is now backgrounded

    assert sid == 5
    topics.ensure_personal_topic.assert_not_awaited()
    board.post_topic_anchor.assert_not_awaited()
    repo.set_topic_thread.assert_not_awaited()
    # T30: no topic yet means NO Mavzu button. The blue create-on-press variant
    # is gone — a send's topic is created with its surfaces, so a callback would
    # be offering a second one.
    force_lang("uz")
    kb = bot.send_rich_message.await_args.kwargs["reply_markup"]
    flat = [b for row in kb.inline_keyboard for b in row]
    assert not [b for b in flat if b.text == BoardTemplates.topic()]


async def test_mark_came_creates_the_topic_when_none_exists(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # F2-32 trigger #1 ("Keldi"): arrival lazily opens the topic if none exists.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=None,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    board = AsyncMock(spec=BoardService)
    svc = _service(
        registry, repo, AsyncMock(spec=Bot), AsyncMock(spec=TopicService), board=board
    )

    await svc.mark_came(5, operator_id=9)

    board.open_topic.assert_awaited_once_with(5, operator_id=9)


async def test_mark_came_skips_open_topic_when_one_already_exists(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=77,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    board = AsyncMock(spec=BoardService)
    svc = _service(
        registry, repo, AsyncMock(spec=Bot), AsyncMock(spec=TopicService), board=board
    )

    await svc.mark_came(5, operator_id=9)

    board.open_topic.assert_not_awaited()


async def test_create_send_logs_started_and_completed(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(send_id=5, lab_id=LAB_ID, status="announced")
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=42)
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
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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
    bot.edit_message_text.assert_awaited_once()
    assert bot.edit_message_text.call_args.kwargs["reply_markup"] is not None
    topics.delete_topic.assert_not_awaited()


async def test_mark_came_syncs_existing_topic(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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


async def test_mark_no_show_keeps_the_topic_and_renames_it_red(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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

    # lab-one §4.1: her room outlives the close — no delete, just the 🔴 tail.
    repo.mark_no_show.assert_awaited_once_with(5, created_by=111)
    topics.delete_topic.assert_not_awaited()
    repo.mark_topic_swept.assert_not_awaited()
    assert bot.edit_forum_topic.await_args.kwargs["name"].startswith("🔴")


async def test_mark_no_show_no_topic_no_delete(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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


async def test_mark_no_show_card_never_shows_a_recreate_button(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # F2-40's unconditional contract: the card NEVER shows a recreate button on
    # a closed send — the append-only topic_created event cannot force it True
    # (the reproduced thread-442 bug, where a stale event outlived a sweep).
    # lab-one §4.1 removed the immediate delete this test used to drive; the
    # keyboard contract it actually guards is unchanged.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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

    svc = _service(registry, repo, bot, topics)
    await svc.mark_no_show(5, operator_id=111)

    topics.delete_topic.assert_not_awaited()
    topics.forget_thread.assert_not_awaited()
    repo.mark_topic_swept.assert_not_awaited()
    # card re-rendered (caption + keyboard in one edit) with NO topic button
    kwargs = bot.edit_message_text.await_args.kwargs
    assert kwargs["reply_markup"].inline_keyboard == []


@pytest.mark.asyncio(loop_scope="session")
async def test_create_send_writes_initial_snapshot(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    from apps.lab.features.board.panels import panel_items

    repo = LabRepository(db_pool)
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=99)
    registry = {
        1: LabConfig(
            lab_id=1,
            name="Lab",
            rooms=one_room(GROUP_ID),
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
    # F2-29: drain the backgrounded surface post before the DB/pool teardown —
    # a dangling task touching an already-cleaned row would leak into a later
    # test (real db_pool, function-scoped cleanup_lab).
    await drain_pending_surface_tasks()
    snap = await repo.read_snapshot(sid)
    assert snap.passport_name == "Rahmonova M."
    assert len(snap.slots) == len(panel_items(LabProgram.DONOR))


async def test_create_send_forwards_contact_link_fields(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # 1c §4.10 / mig lab/003: the producer's dispatch carries the contact link.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.create_send.return_value = 6
    repo.get.return_value = make_lab_send(send_id=6, lab_id=LAB_ID)
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=43)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    await svc.create_send(
        lab_id=LAB_ID,
        program=LabProgram.SURROGATE,
        passport_file_id="pX",
        passport_name="KARIMOVA AZIZA",
        contact_id=101,
        appointment_date=date(2026, 7, 10),
    )
    kwargs = repo.create_send.await_args.kwargs
    assert kwargs["contact_id"] == 101
    assert kwargs["appointment_date"] == date(2026, 7, 10)


async def test_create_send_unchanged_call_still_works(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # Existing callers pass no new args — params must default.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.create_send.return_value = 7
    repo.get.return_value = make_lab_send(send_id=7, lab_id=LAB_ID)
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=44)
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
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="cancelled", board_message_id=42
    )
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    svc = _service(registry, repo, bot, topics)

    await svc.cancel_send(5, reason="rescheduled")

    repo.mark_cancelled.assert_not_awaited()
    bot.edit_message_text.assert_not_awaited()
    topics.delete_topic.assert_not_awaited()


async def test_cancel_send_reschedule_leaves_every_surface_standing(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # T33 (queue §9a iii): a reschedule closes the ROW and nothing else. The
    # card, the topic and the pinned header are handed to the replacement round
    # by `create_send(reschedule_of=…)`, so deleting or tombstoning them here
    # would be throwing away what the next line is about to adopt.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="announced",
        board_message_id=42,
        topic_thread_id=88,
    )
    repo.closed_at.return_value = None
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    svc = _service(registry, repo, bot, topics)

    await svc.cancel_send(5, reason="rescheduled")

    repo.mark_cancelled.assert_awaited_once_with(5, reason="rescheduled", created_by=0)
    topics.delete_topic.assert_not_awaited()
    repo.mark_topic_swept.assert_not_awaited()
    bot.edit_forum_topic.assert_not_awaited()
    bot.delete_messages.assert_not_awaited()
    bot.edit_message_text.assert_not_awaited()


async def test_cancel_send_reasoned_close_shows_by_manager_word(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # Any non-"rescheduled" reason (a terminal close) flips the board to
    # «cancelled by manager» via the tombstone — a reschedule leaves the card
    # untouched for its replacement round (T33). Since 2026-08-07 the tombstone
    # rides the every-copy seam, which paints from the row read back AFTER
    # `mark_cancelled`, so `get` answers the way production does.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    _row = {"send_id": 5, "lab_id": LAB_ID, "board_message_id": 42}
    repo.get.side_effect = [
        make_lab_send(**_row, status="announced"),
        *(make_lab_send(**_row, status="cancelled") for _ in range(2)),
    ]
    repo.closed_at.return_value = None
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, "X")
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    svc = _service(registry, repo, bot, topics)

    await svc.cancel_send(5, reason="closed_by_manager")

    repo.mark_cancelled.assert_awaited_once_with(
        5, reason="closed_by_manager", created_by=0
    )
    force_lang("uz")
    caption = rich_text(bot.edit_message_text.call_args.kwargs["rich_message"])
    # fix-3 §4.17: the tombstone is the same three-zone card, so the cancelled
    # word now rides its dated state line.
    assert BoardTemplates.cancelled_line("12 iyun") in caption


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
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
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


async def test_mark_came_topic_open_failure_degrades_and_still_repaints(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # F2-32 trigger #1 degrade: mark_came already committed ARRIVED — a
    # transient during the lazy open_topic must not kill the board repaint or
    # the sink milestone (the retired eager path's "never fails the send"
    # contract, carried forward to the lazy trigger).
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=None,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    board = AsyncMock(spec=BoardService)
    board.open_topic.side_effect = TelegramNetworkError(
        method=MagicMock(), message="connection reset"
    )
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService), board=board)

    with structlog.testing.capture_logs() as logs:
        await svc.mark_came(5, operator_id=9)  # must NOT raise

    assert any(e["event"] == "lab_topic_open_on_came_failed" for e in logs)
    bot.edit_message_text.assert_awaited()  # the repaint still happened


async def test_mark_came_repaints_the_whole_checklist(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    """F2-54 asked that a status-transition repaint keep the operator's opened
    checklist open. queue №10 answers it structurally: every repaint carries
    all three groups collapsed and the CLIENT keeps whatever he had open, so
    there is no persisted state left for a transition to lose."""
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=77,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    await svc.mark_came(5, operator_id=9)

    tree = bot.edit_message_text.await_args.kwargs["rich_message"]
    assert len(rich_groups(tree)) == 3
    assert rich_rows(tree)  # …and every row travelled with it


async def test_mark_came_refetch_feeds_the_topic_rename(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # F2-32: after the lazy open, mark_came MUST re-fetch the send so the
    # rename branch sees the fresh thread — a stale object (thread None)
    # silently skips the arrival rename (mutation-proven gap).
    stale = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=None,
    )
    fresh = stale.model_copy(update={"topic_thread_id": 77})
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    # Three reads since T7: the initial fetch, the post-open refetch, and the
    # card seam's own — it repaints from the FRESHEST row rather than trusting
    # whatever object the caller happened to be holding.
    repo.get.side_effect = [stale, fresh, fresh]
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.SURROGATE, None)
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    board = AsyncMock(spec=BoardService)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService), board=board)

    await svc.mark_came(5, operator_id=9)

    board.open_topic.assert_awaited_once()
    bot.edit_forum_topic.assert_awaited()  # rename fired off the FRESH thread


async def test_repaint_identity_redraws_the_card_and_renames_the_topic(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    """fix-3 §4.8 (item o): her manager and her name are printed on BOTH the
    board card and the topic title, so a transfer or a corrected passport read
    repaints both where they stand — no state transition involved."""
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=7,
    )
    repo.read_snapshot.return_value = build_initial_snapshot(
        LabProgram.SURROGATE, "KARIMOVA AZIZA"
    )
    repo.manager_pseudonym.return_value = "Дана"
    bot = AsyncMock(spec=Bot)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    await svc.repaint_identity(5)

    bot.edit_message_text.assert_awaited_once()
    bot.edit_forum_topic.assert_awaited_once()
    assert "Дана" in bot.edit_forum_topic.await_args.kwargs["name"]


class _SnapshotSpy:
    """primary-and-transition §4.4 / C2: the belt's check AND its re-cut run
    inside ONE `apply_to_snapshot` transaction, so the panel cannot change
    between them. `AsyncMock(spec=LabRepository)` would never call the mutate —
    this side_effect makes the locked read-modify-write real and records the
    snapshot it produced, so the test asserts on what was actually written."""

    def __init__(self, snapshot: LabSnapshot) -> None:
        self._snapshot = snapshot
        self.result: LabSnapshot = snapshot

    def __call__(
        self,
        _send_id: int,
        mutate: Callable[[LabSnapshot], tuple[LabSnapshot, list[object]]],
    ) -> LabSnapshot:
        self.result, _events = mutate(self._snapshot)
        return self.result


def _snapshot_with_one_fill(program: LabProgram = LabProgram.DONOR) -> LabSnapshot:
    snap = build_initial_snapshot(program, "KARIMOVA AZIZA")
    slots = [
        s.model_copy(update={"filled": True}) if i == 0 else s
        for i, s in enumerate(snap.slots)
    ]
    return snap.model_copy(update={"slots": slots})


async def test_rebuild_send_program_recuts_the_panel_card_and_topic(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    """primary-and-transition §4.4 (was fix-3 §4.14): she switched program while
    the panel is still empty — the panel, the board card and the topic follow
    her, without a re-dispatch."""
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.side_effect = [
        make_lab_send(
            send_id=5,
            lab_id=LAB_ID,
            status="announced",
            program="donor",
            board_message_id=42,
            topic_thread_id=7,
        ),
        make_lab_send(  # re-read AFTER the column moved
            send_id=5,
            lab_id=LAB_ID,
            status="announced",
            program="surrogate",
            board_message_id=42,
            topic_thread_id=7,
        ),
        make_lab_send(  # T7: the card seam reads the freshest row itself
            send_id=5,
            lab_id=LAB_ID,
            status="announced",
            program="surrogate",
            board_message_id=42,
            topic_thread_id=7,
        ),
    ]
    spy = _SnapshotSpy(build_initial_snapshot(LabProgram.DONOR, "KARIMOVA AZIZA"))
    repo.apply_to_snapshot.side_effect = spy
    repo.read_snapshot.return_value = build_initial_snapshot(
        LabProgram.DONOR, "KARIMOVA AZIZA"
    )
    repo.manager_pseudonym.return_value = "Дана"
    bot = AsyncMock(spec=Bot)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    await svc.rebuild_send_program(5, LabProgram.SURROGATE)

    repo.set_program.assert_awaited_once_with(5, LabProgram.SURROGATE)
    saved = spy.result
    assert saved.program is LabProgram.SURROGATE
    assert [s.panel_item for s in saved.slots] == [
        item.id for item in panel_items(LabProgram.SURROGATE)
    ]
    bot.edit_message_text.assert_awaited_once()
    assert (
        bot.edit_forum_topic.await_args.kwargs["icon_custom_emoji_id"]
        == PROGRAM_TOPIC_ICON["surrogate"]
    )


async def test_rebuild_send_program_refuses_a_panel_that_already_holds_a_fill(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # primary-and-transition §4.4: the belt guards FILLS, not arrival. A panel
    # with any filled slot is never re-cut under the operator's hands — and the
    # divergence is LOUD (grill G2: a switch raced a concurrent accept).
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", program="donor"
    )
    repo.apply_to_snapshot.side_effect = _SnapshotSpy(_snapshot_with_one_fill())
    bot = AsyncMock(spec=Bot)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    with structlog.testing.capture_logs() as logs:
        await svc.rebuild_send_program(5, LabProgram.SURROGATE)

    repo.set_program.assert_not_awaited()
    assert any(
        e["event"] == "lab_rebuild_program_refused"
        and e["log_level"] == "error"
        and e["reason"] == "filled_slots"
        for e in logs
    )


async def test_rebuild_send_program_recuts_an_arrived_send_with_an_empty_panel(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # The owner's «пришла, но сдача сорвалась» escape, lab-side: she is at the
    # lab but nothing is collected yet, so the panel still follows her switch.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.side_effect = [
        make_lab_send(
            send_id=5,
            lab_id=LAB_ID,
            status="arrived",
            program="donor",
            board_message_id=42,
            topic_thread_id=7,
        ),
        make_lab_send(
            send_id=5,
            lab_id=LAB_ID,
            status="arrived",
            program="surrogate",
            board_message_id=42,
            topic_thread_id=7,
        ),
        make_lab_send(  # T7: the card seam reads the freshest row itself
            send_id=5,
            lab_id=LAB_ID,
            status="arrived",
            program="surrogate",
            board_message_id=42,
            topic_thread_id=7,
        ),
    ]
    spy = _SnapshotSpy(build_initial_snapshot(LabProgram.DONOR, "KARIMOVA AZIZA"))
    repo.apply_to_snapshot.side_effect = spy
    repo.read_snapshot.return_value = build_initial_snapshot(
        LabProgram.DONOR, "KARIMOVA AZIZA"
    )
    repo.manager_pseudonym.return_value = "Дана"
    bot = AsyncMock(spec=Bot)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    await svc.rebuild_send_program(5, LabProgram.SURROGATE)

    repo.set_program.assert_awaited_once_with(5, LabProgram.SURROGATE)
    saved = spy.result
    assert [s.panel_item for s in saved.slots] == [
        item.id for item in panel_items(LabProgram.SURROGATE)
    ]
    bot.edit_message_text.assert_awaited_once()
    assert (
        bot.edit_forum_topic.await_args.kwargs["icon_custom_emoji_id"]
        == PROGRAM_TOPIC_ICON["surrogate"]
    )


async def test_rebuild_send_program_still_refuses_a_cancelled_send(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # A finished send is nobody's to re-cut — the status arm refuses BEFORE the
    # snapshot is ever touched, and stays INFO (no divergence to page).
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="cancelled", program="donor"
    )
    bot = AsyncMock(spec=Bot)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    with structlog.testing.capture_logs() as logs:
        await svc.rebuild_send_program(5, LabProgram.SURROGATE)

    repo.apply_to_snapshot.assert_not_awaited()
    repo.set_program.assert_not_awaited()
    assert any(
        e["event"] == "lab_rebuild_program_refused"
        and e["log_level"] == "info"
        and e["reason"] == "status"
        for e in logs
    )


async def test_rebuild_send_program_on_a_vanished_send_is_quiet(
    registry: dict[int, LabConfig],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.return_value = None
    bot = AsyncMock(spec=Bot)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    await svc.rebuild_send_program(404, LabProgram.SURROGATE)  # must not raise

    repo.set_program.assert_not_awaited()


async def test_repaint_identity_on_a_vanished_send_is_quiet(
    registry: dict[int, LabConfig],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.get.return_value = None
    bot = AsyncMock(spec=Bot)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    await svc.repaint_identity(404)  # must not raise

    bot.edit_message_text.assert_not_awaited()


# ---- primary-and-transition T9: the carry-forward top-up (§4.6) ------------


def _full_panel(program: LabProgram, passport: str = "KARIMOVA AZIZA") -> LabSnapshot:
    """A finished round: every slot of `program` filled."""
    snap = build_initial_snapshot(program, passport)
    return snap.model_copy(
        update={"slots": [s.model_copy(update={"filled": True}) for s in snap.slots]}
    )


async def test_a_carried_send_starts_from_the_previous_panel(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # §4.6: a completed SURROGATE girl transitioning to the combined program
    # arrives 34/37 ticked — the lab collects only the diff, in ANY lab.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.create_send.return_value = 9
    repo.read_snapshot.return_value = _full_panel(LabProgram.SURROGATE)
    repo.get.return_value = make_lab_send(
        send_id=9, lab_id=LAB_ID, status="announced", board_message_id=None
    )
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=42)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    await svc.create_send(
        lab_id=LAB_ID,
        program=LabProgram.SURROGATE_DONOR,
        passport_file_id="p",
        passport_name="KARIMOVA AZIZA",
        carry_from_send_id=5,
    )
    await drain_pending_surface_tasks()

    saved = repo.set_snapshot.await_args.args[1]
    assert len(saved.slots) == 37
    assert sum(1 for s in saved.slots if s.filled) == 34
    assert {s.panel_item for s in saved.slots if not s.filled} == {
        "amh",
        "infection_smears",
        "us_pelvis_afc",
    }


async def test_a_carried_send_drops_the_previous_rounds_collected_marks(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # The SLOTS carry; the previous round's own bookkeeping does not — else the
    # lab would re-report a round that is already closed.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.create_send.return_value = 9
    previous = _full_panel(LabProgram.SURROGATE).model_copy(
        update={
            "collected": True,
            "collected_reported": True,
            "collected_by": 7,
            "header_message_id": 99,
            "trail": [
                FileTrail(
                    file_id="f1",
                    verdict=FileVerdict.ACCEPTED,
                    form_date=None,
                    seen_description="OAK",
                    processed_at=datetime(2026, 7, 20, tzinfo=UTC),
                )
            ],
        }
    )
    repo.read_snapshot.return_value = previous
    repo.get.return_value = make_lab_send(
        send_id=9, lab_id=LAB_ID, status="announced", board_message_id=None
    )
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=42)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    await svc.create_send(
        lab_id=LAB_ID,
        program=LabProgram.SURROGATE,
        passport_file_id="p",
        passport_name="KARIMOVA AZIZA",
        carry_from_send_id=5,
    )
    await drain_pending_surface_tasks()

    saved = repo.set_snapshot.await_args.args[1]
    assert saved.collected is False
    assert saved.collected_reported is False
    assert saved.collected_by is None
    assert saved.collected_at is None
    assert saved.header_message_id is None
    assert saved.trail == []


async def test_a_send_without_a_carry_is_born_empty(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # Today's path, byte-identical: a first round reads no previous snapshot.
    repo = AsyncMock(spec=LabRepository)
    repo.came_at.return_value = None
    # The round is OPEN — `mark_came`/`mark_no_show` refuse a press on a
    # closed one (test_closed_round_is_not_reopened.py owns that half).
    repo.closing_event_at.return_value = None
    repo.create_send.return_value = 9
    repo.get.return_value = make_lab_send(
        send_id=9, lab_id=LAB_ID, status="announced", board_message_id=None
    )
    repo.manager_pseudonym.return_value = None
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=42)
    svc = _service(registry, repo, bot, AsyncMock(spec=TopicService))

    with structlog.testing.capture_logs() as logs:
        await svc.create_send(
            lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="p"
        )
    await drain_pending_surface_tasks()

    saved = repo.set_snapshot.await_args.args[1]
    assert len(saved.slots) == 35
    assert not any(s.filled for s in saved.slots)
    # No carry pointer was followed — the carry branch never ran.
    assert not any(e["event"] == "lab_send_carried_forward" for e in logs)
