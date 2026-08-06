"""BoardService.deliver_message (1d №6b infra): the girl-topic
posting with media by kind — the Q&A transport half. Returns the TEXT
message id (the C12 pairing anchor)."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import SendMessage

from apps.lab.config import LabConfig
from apps.lab.models.send import LabSend
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from libs.core.timezone import now_tashkent
from libs.flows.delivered_refs import DeliveredKind, DeliveredRefsRepo
from libs.lab_link import LabChannelClosedError
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import one_room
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
            rooms=one_room(GROUP_ID),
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
    repo = AsyncMock(spec=LabRepository)
    # Default: the round is OPEN — lab-one §4.4's guard only fires on a closed
    # one, and an AsyncMock's default truthy return would fire it everywhere.
    repo.closing_event_at.return_value = None
    svc = BoardService(
        repo=repo,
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
    with patch.object(BoardService, "open_topic", AsyncMock(return_value=555)):
        await svc.deliver_message(
            lab_id=LAB_ID,
            send_id=5,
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


async def test_deliver_thread_gone_rebuilds_and_redelivers_an_OPEN_round() -> None:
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


async def test_deliver_into_a_closed_rounds_gone_thread_refuses_to_rebuild() -> None:
    """lab-one §4.4: the sweep ended this channel on purpose — a delivery must
    not resurrect it. A new dispatch opens a fresh one."""
    topics = AsyncMock(spec=TopicService)
    svc, bot = _service(registry=_cfg(), topics=topics)
    bot.send_message.side_effect = [_thread_gone(), MagicMock(message_id=905)]
    repo = cast(AsyncMock, svc._repo)
    repo.closing_event_at.return_value = now_tashkent()
    with (
        patch.object(BoardService, "open_topic", AsyncMock(side_effect=[16, 77])),
        pytest.raises(LabChannelClosedError),
    ):
        await svc.deliver_message(lab_id=LAB_ID, send_id=5, text_uz="Savol?", files=[])
    # nothing was rebuilt and nothing was re-posted
    repo.mark_topic_swept.assert_not_awaited()
    topics.forget_thread.assert_not_awaited()


async def test_deliver_into_a_closed_round_with_no_thread_refuses_immediately(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """The swept round has topic_thread_id NULL, so `open_topic` would create a
    brand-new topic before any post — the guard fires first."""
    svc, bot = _service(registry=_cfg())
    repo = cast(AsyncMock, svc._repo)
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="cancelled", topic_thread_id=None
    )
    repo.closing_event_at.return_value = now_tashkent()
    with pytest.raises(LabChannelClosedError):
        await svc.deliver_message(lab_id=LAB_ID, send_id=5, text_uz="Savol?", files=[])
    bot.send_message.assert_not_awaited()
