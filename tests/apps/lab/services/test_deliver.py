"""BoardService.deliver_message (1d №6b infra): girl-topic / general-topic
posting with media by kind — the Q&A transport half. Returns the TEXT
message id (the C12 pairing anchor)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.services.conftest import _instant

LAB_ID = 7
GROUP_ID = -1001234567890


def _cfg(general_topic_id: int | None = None) -> dict[int, LabConfig]:
    return {
        LAB_ID: LabConfig(
            lab_id=LAB_ID,
            name="Lab",
            group_id=GROUP_ID,
            board_topic_id=2,
            panel="surrogate",
            general_topic_id=general_topic_id,
        )
    }


def _service(
    *,
    registry: dict[int, LabConfig],
    topics: TopicService | None = None,
    partners: LabPartnersRepository | None = None,
) -> tuple[BoardService, AsyncMock]:
    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=901)
    bot.send_photo.return_value = MagicMock(message_id=902)
    bot.send_document.return_value = MagicMock(message_id=903)
    svc = BoardService(
        repo=AsyncMock(spec=LabRepository),
        topic_service=topics or AsyncMock(spec=TopicService),
        sender=GroupSender(bot, sleeper=_instant),
        registry=registry,
        partners=partners,
    )
    return svc, bot


async def test_deliver_to_girl_topic_returns_message_id() -> None:
    svc, bot = _service(registry=_cfg())
    with patch.object(
        BoardService, "open_topic", AsyncMock(return_value=555)
    ) as opener:
        msg_id = await svc.deliver_message(
            lab_id=LAB_ID, send_id=5, text_uz="Manager: Savol?", files=[]
        )
    opener.assert_awaited_once_with(5, operator_id=0)
    assert msg_id == 901
    kwargs = bot.send_message.await_args.kwargs
    assert kwargs["chat_id"] == GROUP_ID
    assert kwargs["message_thread_id"] == 555
    assert kwargs["text"] == "Manager: Savol?"


async def test_deliver_sends_media_by_kind() -> None:
    # A Telegram photo file_id cannot ride sendDocument — the caller supplies
    # the captured KIND per file.
    svc, bot = _service(registry=_cfg())
    with patch.object(BoardService, "open_topic", AsyncMock(return_value=555)):
        await svc.deliver_message(
            lab_id=LAB_ID,
            send_id=5,
            text_uz="Mana fayl",
            files=[("f-photo", "photo"), ("f-doc", "document")],
        )
    assert bot.send_photo.await_args.kwargs["photo"] == "f-photo"
    assert bot.send_photo.await_args.kwargs["message_thread_id"] == 555
    assert bot.send_document.await_args.kwargs["document"] == "f-doc"


async def test_deliver_general_creates_and_persists_topic() -> None:
    topics = AsyncMock(spec=TopicService)
    topics.ensure_personal_topic.return_value = 777
    partners = AsyncMock(spec=LabPartnersRepository)
    svc, bot = _service(registry=_cfg(), topics=topics, partners=partners)

    msg_id = await svc.deliver_message(
        lab_id=LAB_ID, send_id=None, text_uz="Umumiy savol", files=[]
    )

    topics.ensure_personal_topic.assert_awaited_once_with(
        group_id=GROUP_ID, key=f"lab_general:{LAB_ID}", name="❓ Общие вопросы"
    )
    partners.set_general_topic_id.assert_awaited_once_with(LAB_ID, 777)
    assert msg_id == 901
    assert bot.send_message.await_args.kwargs["message_thread_id"] == 777


async def test_deliver_general_reuses_persisted_topic() -> None:
    topics = AsyncMock(spec=TopicService)
    partners = AsyncMock(spec=LabPartnersRepository)
    svc, bot = _service(
        registry=_cfg(general_topic_id=777), topics=topics, partners=partners
    )

    await svc.deliver_message(
        lab_id=LAB_ID, send_id=None, text_uz="Yana savol", files=[]
    )

    topics.ensure_personal_topic.assert_not_awaited()
    partners.set_general_topic_id.assert_not_awaited()
    assert bot.send_message.await_args.kwargs["message_thread_id"] == 777
