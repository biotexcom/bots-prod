"""BoardService.deliver_message (1d №6b infra): girl-topic / general-topic
posting with media by kind — the Q&A transport half. Returns the TEXT
message id (the C12 pairing anchor)."""

from __future__ import annotations

from typing import cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import SendMessage

from apps.lab.config import LabConfig
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from libs.flows.delivered_refs import DeliveredKind, DeliveredRefsRepo
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.services.conftest import _instant


def _thread_gone() -> TelegramBadRequest:
    return TelegramBadRequest(
        method=SendMessage(chat_id=1, text="x"),
        message="Bad Request: message thread not found",
    )


LAB_ID = 7
GROUP_ID = -1001234567890


def _cfg() -> dict[int, LabConfig]:
    return {
        LAB_ID: LabConfig(
            lab_id=LAB_ID,
            name="Lab",
            group_id=GROUP_ID,
        )
    }


def _service(
    *,
    registry: dict[int, LabConfig],
    topics: TopicService | None = None,
    delivered: AsyncMock | None = None,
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
        delivered=delivered or AsyncMock(spec=DeliveredRefsRepo),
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


async def test_lab_deliver_records_text_and_files() -> None:
    # f8b row 16 writer 5: the lab delivery writes one MANAGER_MSG ref for the
    # text and one FILE ref per posted file.
    import asyncpg

    delivered = AsyncMock(spec=DeliveredRefsRepo)
    svc, _bot = _service(registry=_cfg(), delivered=delivered)
    with patch.object(BoardService, "open_topic", AsyncMock(return_value=555)):
        await svc.deliver_message(
            lab_id=LAB_ID,
            send_id=5,
            text_uz="Mana fayl",
            files=[("f-photo", "photo")],
            sender_id=4001,
        )
    assert delivered.record.await_count == 2
    file_kw = delivered.record.await_args_list[0].kwargs
    assert file_kw["kind"] is DeliveredKind.FILE
    assert file_kw["message_id"] == 902
    assert file_kw["thread_id"] == 555
    assert file_kw["ref"] == {
        "file_id": "f-photo",
        "send_id": 5,
        "file_no": None,
        "label": "photo",
    }
    msg_kw = delivered.record.await_args_list[1].kwargs
    assert msg_kw["kind"] is DeliveredKind.MANAGER_MSG
    assert msg_kw["message_id"] == 901
    assert msg_kw["ref"] == {"sender_id": 4001, "event_id": None}

    # C15: a ref-write failure never breaks the delivery.
    delivered.record.side_effect = asyncpg.PostgresError("boom")
    with patch.object(BoardService, "open_topic", AsyncMock(return_value=555)):
        msg_id = await svc.deliver_message(
            lab_id=LAB_ID, send_id=5, text_uz="Yana", files=[], sender_id=4001
        )
    assert msg_id == 901


async def test_lab_deliver_general_records_thread_none() -> None:
    # C4: General rows store thread_id=NULL (the wire truth — F-2A-1).
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    svc, _bot = _service(
        registry=_cfg(), topics=AsyncMock(spec=TopicService), delivered=delivered
    )
    await svc.deliver_message(
        lab_id=LAB_ID, send_id=None, text_uz="Umumiy", files=[], sender_id=4001
    )
    msg_kw = delivered.record.await_args_list[-1].kwargs
    assert msg_kw["thread_id"] is None


async def test_lab_deliver_with_origin_merges_it_into_manager_ref() -> None:
    # f8c R4: a doctor question delivered into the lab carries its origin so the
    # lab's answer routes back (Task 12 latest_with_origin resolution).
    from libs.lab_link import RelayOrigin

    delivered = AsyncMock(spec=DeliveredRefsRepo)
    svc, _bot = _service(
        registry=_cfg(), topics=AsyncMock(spec=TopicService), delivered=delivered
    )
    origin = RelayOrigin(
        pid=7, contact_id=99, case_id=3, duty="donor_verdict", doctor_group_id=-555
    )
    await svc.deliver_message(
        lab_id=LAB_ID,
        send_id=None,
        text_uz="Doktor savoli",
        files=[],
        sender_id=4001,
        origin=origin,
    )
    msg_kw = delivered.record.await_args_list[-1].kwargs
    assert msg_kw["kind"] is DeliveredKind.MANAGER_MSG
    assert msg_kw["ref"] == {
        "sender_id": 4001,
        "event_id": None,
        "origin": origin.dump(),
    }


async def test_deliver_general_targets_general_thread() -> None:
    # item 15: girl-less delivery lands in General; the separate «❓ Общие
    # вопросы» topic + its persist are retired. General has no addressable
    # thread id → the send goes out with message_thread_id=None (thread 1 is a
    # myth the real API rejects; F-2A-1), NOT 1.
    topics = AsyncMock(spec=TopicService)
    svc, bot = _service(registry=_cfg(), topics=topics)

    msg_id = await svc.deliver_message(
        lab_id=LAB_ID, send_id=None, text_uz="Umumiy savol", files=[]
    )

    assert bot.send_message.await_args.kwargs["message_thread_id"] is None
    topics.ensure_personal_topic.assert_not_awaited()  # no separate topic
    assert msg_id == 901


async def test_deliver_thread_gone_rebuilds_and_redelivers() -> None:
    topics = AsyncMock(spec=TopicService)
    svc, bot = _service(registry=_cfg(), topics=topics)
    bot.send_message.side_effect = [_thread_gone(), MagicMock(message_id=905)]
    repo = cast(AsyncMock, svc._repo)  # AsyncMock from the harness
    with patch.object(
        BoardService, "open_topic", AsyncMock(side_effect=[16, 77])
    ) as opener:
        msg_id = await svc.deliver_message(
            lab_id=LAB_ID, send_id=5, text_uz="Savol?", files=[]
        )
    assert msg_id == 905
    repo.mark_topic_swept.assert_awaited_once_with(5)
    topics.forget_thread.assert_awaited_once_with(group_id=GROUP_ID, key="send:5")
    assert opener.await_count == 2  # original + rebuild
    assert bot.send_message.await_args.kwargs["message_thread_id"] == 77


async def test_deliver_double_thread_gone_raises() -> None:
    svc, bot = _service(registry=_cfg())
    bot.send_message.side_effect = [_thread_gone(), _thread_gone()]
    with (
        patch.object(BoardService, "open_topic", AsyncMock(side_effect=[16, 77])),
        pytest.raises(TelegramBadRequest),
    ):
        await svc.deliver_message(lab_id=LAB_ID, send_id=5, text_uz="Savol?", files=[])


async def test_deliver_general_thread_gone_propagates() -> None:
    # thread 1 (General) cannot be deleted — no rebuild path for send_id=None.
    svc, bot = _service(registry=_cfg())
    bot.send_message.side_effect = _thread_gone()
    with pytest.raises(TelegramBadRequest):
        await svc.deliver_message(
            lab_id=LAB_ID, send_id=None, text_uz="Umumiy", files=[]
        )
