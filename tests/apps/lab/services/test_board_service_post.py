"""№9 (d): the lab delivery is ONE album, and the words point at it.

`BoardService._post` used to send each file as its own message and then drop the
text underneath, anchored to nothing — while the BRAIN sender next door already
albums correctly. The owner saw the difference live (queue §9 tail). The pack now
rides `post_file_albums`, and the closing text replies to the album's FIRST
message so the words visibly belong to the files they describe.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from libs.flows.delivered_refs import DeliveredRefsRepo
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import one_room
from tests.apps.lab.services.conftest import _instant

LAB_ID = 7
GROUP_ID = -1001234567890
THREAD_ID = 555


def _cfg() -> dict[int, LabConfig]:
    return {LAB_ID: LabConfig(lab_id=LAB_ID, name="Lab", rooms=one_room(GROUP_ID))}


def _service() -> tuple[BoardService, AsyncMock]:
    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=901)
    bot.send_photo.return_value = MagicMock(message_id=902)
    bot.send_document.return_value = MagicMock(message_id=903)
    bot.send_video.return_value = MagicMock(message_id=904)
    # Telegram answers sendMediaGroup with ONE Message per media item; the
    # delivery's `zip(files, ids, strict=True)` ref-writer depends on that
    # parity, so the fake honours it instead of returning a fixed list.
    album_ids = iter(range(910, 999))

    async def _album(*_args: object, **kwargs: object) -> list[MagicMock]:
        media = kwargs["media"]
        assert isinstance(media, list)
        return [MagicMock(message_id=next(album_ids)) for _ in media]

    bot.send_media_group.side_effect = _album
    repo = AsyncMock(spec=LabRepository)
    repo.closing_event_at.return_value = None
    svc = BoardService(
        repo=repo,
        topic_service=AsyncMock(spec=TopicService),
        sender=GroupSender(bot, sleeper=_instant),
        registry=_cfg(),
        delivered=AsyncMock(spec=DeliveredRefsRepo),
    )
    return svc, bot


async def _deliver(
    svc: BoardService,
    files: list[tuple[str, str]],
    *,
    reply_to: int | None = None,
) -> int:
    with patch.object(BoardService, "open_topic", AsyncMock(return_value=THREAD_ID)):
        return await svc.deliver_message(
            lab_id=LAB_ID,
            send_id=5,
            text_uz="Mana natijalar",
            files=files,  # type: ignore[arg-type]  # FileKind is a Literal alias
            reply_to_message_id=reply_to,
        )


async def test_three_files_ride_one_album() -> None:
    svc, bot = _service()

    await _deliver(svc, [("f1", "photo"), ("f2", "photo"), ("f3", "photo")])

    bot.send_media_group.assert_awaited_once()
    assert bot.send_photo.await_count == 0
    media = bot.send_media_group.await_args.kwargs["media"]
    assert [m.media for m in media] == ["f1", "f2", "f3"]


async def test_the_text_is_anchored_to_the_album() -> None:
    svc, bot = _service()

    await _deliver(svc, [("f1", "photo"), ("f2", "photo"), ("f3", "photo")])

    params = bot.send_message.await_args.kwargs["reply_parameters"]
    assert params is not None
    assert params.message_id == 910  # the album's FIRST posted id


async def test_an_explicit_reply_to_still_wins() -> None:
    """The caller's anchor is a stronger fact than the album's own head."""
    svc, bot = _service()

    await _deliver(svc, [("f1", "photo"), ("f2", "photo")], reply_to=777)

    assert bot.send_message.await_args.kwargs["reply_parameters"].message_id == 777


async def test_a_single_file_still_posts_as_one_message() -> None:
    """Telegram takes 2–10 items per album; `post_file_albums` posts a lone file
    as a plain send, and the text still anchors to it."""
    svc, bot = _service()

    await _deliver(svc, [("f1", "photo")])

    bot.send_media_group.assert_not_awaited()
    bot.send_photo.assert_awaited_once()
    assert bot.send_message.await_args.kwargs["reply_parameters"].message_id == 902


async def test_mixed_kinds_partition_and_the_text_anchors_to_the_first() -> None:
    """Album homogeneity: a photo pair and a document pair are TWO albums, and
    the words hang under the FIRST one."""
    svc, bot = _service()

    await _deliver(
        svc,
        [("f1", "photo"), ("f2", "photo"), ("d1", "document"), ("d2", "document")],
    )

    assert bot.send_media_group.await_count == 2
    assert bot.send_message.await_args.kwargs["reply_parameters"].message_id == 910


async def test_a_text_only_delivery_anchors_nothing() -> None:
    svc, bot = _service()

    await _deliver(svc, [])

    assert bot.send_message.await_args.kwargs["reply_parameters"] is None


async def test_the_returned_file_ids_are_the_albums_in_posted_order() -> None:
    """`deliver_message` writes one FILE ref per posted id — the order it records
    is now the album's."""
    svc, _bot = _service()
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    svc._delivered = delivered

    await _deliver(svc, [("f1", "photo"), ("f2", "photo"), ("f3", "photo")])

    file_ids = [
        c.kwargs["message_id"]
        for c in delivered.record.await_args_list
        if c.kwargs["ref"].get("file_id") is not None
    ]
    assert file_ids == [910, 911, 912]
