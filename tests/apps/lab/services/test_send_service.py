"""SendService — create_send + came/no_show transitions."""

from collections.abc import Callable
from datetime import date
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
import structlog
from aiogram import Bot

from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.send_service import SendService
from apps.lab.config import LabConfig
from libs.topics.topic_service import TopicService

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
            board_topic_id=BOARD_TOPIC_ID,
            panel="surrogate",
        )
    }


def _service(
    registry: dict[int, LabConfig],
    repo: LabRepository,
    bot: Bot,
    topics: TopicService,
) -> SendService:
    return SendService(repo=repo, bot=bot, registry=registry, topic_service=topics)


async def test_create_send_posts_board_photo(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(send_id=5, lab_id=LAB_ID, status="announced")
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
    assert kwargs["message_thread_id"] == BOARD_TOPIC_ID
    assert kwargs["photo"] == "pX"
    repo.set_board_message_id.assert_awaited_once_with(5, 42)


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
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    await svc.mark_came(5, operator_id=111)

    repo.mark_came.assert_awaited_once_with(5, created_by=111)
    bot.edit_message_caption.assert_awaited_once()
    bot.edit_message_reply_markup.assert_awaited_once()
    topics.delete_topic.assert_not_awaited()


async def test_mark_came_syncs_existing_topic(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="arrived",
        board_message_id=42,
        topic_thread_id=88,
    )
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    await svc.mark_came(5, operator_id=111)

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
    repo.has_event.return_value = True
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
    repo.has_event.return_value = False
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)

    svc = _service(registry, repo, bot, topics)
    await svc.mark_no_show(5, operator_id=111)

    topics.delete_topic.assert_not_awaited()
    repo.mark_topic_swept.assert_not_awaited()


async def test_mark_no_show_delete_failure_keeps_topic_and_button(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    # When the immediate topic delete FAILS (bot kicked / lost rights), the mark
    # is kept: no forget_thread, no mark_topic_swept, and the no-show card still
    # carries 📂 (has_topic=True from the surviving topic_created event) so the
    # operator can rebuild — the sweep won't reclaim a no-show row.
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5,
        lab_id=LAB_ID,
        status="no_show",
        board_message_id=42,
        topic_thread_id=88,
    )
    repo.has_event.return_value = True
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    topics.delete_topic.return_value = False  # delete failed

    svc = _service(registry, repo, bot, topics)
    await svc.mark_no_show(5, operator_id=111)

    topics.delete_topic.assert_awaited_once_with(group_id=GROUP_ID, thread_id=88)
    topics.forget_thread.assert_not_awaited()
    repo.mark_topic_swept.assert_not_awaited()
    # card re-rendered with the 📂 rebuild button still present
    _, kwargs = bot.edit_message_reply_markup.await_args
    texts = [b.text for row in kwargs["reply_markup"].inline_keyboard for b in row]
    assert any("📂" in t for t in texts)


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
            board_topic_id=BOARD_TOPIC_ID,
            panel="donor",
        )
    }
    svc = SendService(
        repo=repo,
        bot=bot,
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
