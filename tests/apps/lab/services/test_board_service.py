"""BoardService — topic open/rebuild, jump-link, list toggle."""

from collections.abc import Callable
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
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
            board_topic_id=BOARD_TOPIC_ID,
            panel="surrogate",
        )
    }


def _service(
    registry: dict[int, LabConfig],
    repo: LabRepository,
    bot: Bot,
    topics: TopicService,
) -> BoardService:
    return BoardService(
        repo=repo,
        topic_service=topics,
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
    )


async def test_first_open_posts_and_pins_passport(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=None
    )
    repo.has_event.return_value = False  # no prior topic_created → first create
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=70)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 88

    svc = _service(registry, repo, bot, topics)
    thread = await svc.open_topic(5, operator_id=111)

    assert thread == 88
    bot.send_photo.assert_awaited_once()
    bot.pin_chat_message.assert_awaited_once()
    repo.set_topic_thread.assert_awaited_once_with(
        5, 88, restored=False, created_by=111
    )


async def test_open_existing_live_topic_does_not_repost(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=88
    )
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 88

    svc = _service(registry, repo, bot, topics)
    thread = await svc.open_topic(5, operator_id=111)

    assert thread == 88
    bot.send_photo.assert_not_awaited()
    repo.touch_activity.assert_awaited_once_with(5)
    repo.set_topic_thread.assert_not_awaited()


async def test_open_after_sweep_rebuilds_and_marks_restored(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="arrived", topic_thread_id=None
    )
    repo.has_event.return_value = True  # prior topic_created exists → rebuild
    repo.passport_files.return_value = []
    bot = AsyncMock(spec=Bot)
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 99

    svc = _service(registry, repo, bot, topics)
    thread = await svc.open_topic(5, operator_id=111)

    assert thread == 99
    topics.rebuild_from_files.assert_awaited_once()
    bot.send_photo.assert_not_awaited()
    repo.set_topic_thread.assert_awaited_once_with(5, 99, restored=True, created_by=111)


def test_jump_link(registry: dict[int, LabConfig]) -> None:
    svc = _service(registry, AsyncMock(), AsyncMock(), AsyncMock())
    assert svc.jump_link(GROUP_ID, 55) == "https://t.me/c/1234567890/55"


async def test_toggle_list_reveals_panel_item(
    registry: dict[int, LabConfig], make_lab_send: Callable[..., LabSend]
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", program=LabProgram.DONOR
    )
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.DONOR, None)
    repo.has_event.return_value = False
    svc = _service(registry, repo, AsyncMock(), AsyncMock())

    cap, _kb = await svc.toggle_list(5, show=True)
    assert "⬜" in cap  # a checklist item appeared
