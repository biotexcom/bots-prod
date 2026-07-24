"""DoctorDeliveryService — D6 video decision + board.post_to_topic (ф4 T10)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from apps.doctor.config import DoctorGroupConfig
from apps.doctor.models.enums import DoctorGroupLabel
from apps.doctor.services.board_service import DoctorBoardService, PostedFile
from apps.doctor.services.delivery import (
    DeliveryItem,
    DeliveryMessage,
    DoctorDeliveryService,
)

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_CFG = DoctorGroupConfig(
    group_db_id=1, tg_group_id=-100, label=DoctorGroupLabel.DOCTOR_1
)


class _FakeBlob:
    def __init__(self) -> None:
        self.downloaded: list[str] = []

    async def download(self, gs_uri: str, dest: Path) -> None:
        self.downloaded.append(gs_uri)
        dest.write_bytes(b"video-bytes")

    async def put_file(self, path: Path, *, key: str, mime: str) -> str:
        raise NotImplementedError

    async def list_keys(self, *, prefix: str) -> list[tuple[str, int]]:
        raise NotImplementedError

    async def delete_key(self, key: str, *, generation: int) -> bool:
        raise NotImplementedError


def _board() -> AsyncMock:
    board = AsyncMock(spec=DoctorBoardService)
    board.post_to_topic.side_effect = (
        lambda *, cfg, case_id, thread_id, items, caption: [
            PostedFile(file_id=it.file_id, kind=it.kind, caption=caption, message_id=i)
            for i, it in enumerate(items)
        ]
    )
    return board


def _video(size: int | None, gs: str | None) -> DeliveryItem:
    return DeliveryItem(file_id="vid", kind="video", size_bytes=size, gs_uri=gs)


def _doc(fid: str) -> DeliveryItem:
    return DeliveryItem(file_id=fid, kind="document", size_bytes=10, gs_uri="gs://d")


async def test_oversize_video_falls_back_to_separate_send() -> None:
    board = _board()
    blob = _FakeBlob()
    svc = DoctorDeliveryService(board=board, blob=blob)
    msg = DeliveryMessage(
        items=(_video(200 * 1024 * 1024, "gs://v"), _doc("b1")),
        caption="УЗИ",
        carries_video=True,
    )
    await svc.deliver(cfg=_CFG, case_id=1, thread_id=5, messages=(msg,))

    assert blob.downloaded == []  # oversize → never downloaded
    # two post_to_topic calls: the fallback video message + the documents album
    calls = board.post_to_topic.await_args_list
    video_call = next(c for c in calls if c.kwargs["items"][0].kind == "video")
    assert len(video_call.kwargs["items"]) == 1  # video posted alone
    album_call = next(
        c for c in calls if all(i.kind != "video" for i in c.kwargs["items"])
    )
    assert [i.file_id for i in album_call.kwargs["items"]] == ["b1"]


async def test_in_cap_video_downloads_and_rides_in_album() -> None:
    board = _board()
    blob = _FakeBlob()
    svc = DoctorDeliveryService(board=board, blob=blob)
    msg = DeliveryMessage(
        items=(_video(10, "gs://v"), _doc("b1")),
        caption="УЗИ",
        carries_video=True,
    )
    await svc.deliver(cfg=_CFG, case_id=1, thread_id=5, messages=(msg,))

    assert blob.downloaded == ["gs://v"]  # in-cap → downloaded
    album_call = board.post_to_topic.await_args_list[-1]
    items = album_call.kwargs["items"]
    video_item = next(i for i in items if i.file_id == "vid")
    assert video_item.upload_path is not None  # rides in album as an upload
    assert video_item.kind == "document"  # re-uploaded into a documents album


async def test_video_download_failure_falls_back() -> None:
    # D6: a GCS download failure must degrade to the file_id fallback, not abort
    # the whole delivery (the video-catch must cover google errors, not just OSError).
    board = _board()
    blob = _FakeBlob()
    blob.download = AsyncMock(  # type: ignore[method-assign]
        side_effect=GoogleAPIError("gcs 503")
    )
    svc = DoctorDeliveryService(board=board, blob=blob)
    msg = DeliveryMessage(
        items=(_video(10, "gs://v"), _doc("b1")),
        caption="УЗИ",
        carries_video=True,
    )
    posted = await svc.deliver(cfg=_CFG, case_id=1, thread_id=5, messages=(msg,))

    # delivery still completes (blood doc + the video posted alone as fallback)
    assert "b1" in [p.file_id for p in posted]
    video_call = next(
        c
        for c in board.post_to_topic.await_args_list
        if c.kwargs["items"][0].kind == "video"
    )
    assert len(video_call.kwargs["items"]) == 1  # video posted alone, not uploaded


async def test_video_without_gs_uri_falls_back() -> None:
    board = _board()
    blob = _FakeBlob()
    svc = DoctorDeliveryService(board=board, blob=blob)
    msg = DeliveryMessage(
        items=(_video(10, None), _doc("b1")),
        caption="УЗИ",
        carries_video=True,
    )
    await svc.deliver(cfg=_CFG, case_id=1, thread_id=5, messages=(msg,))
    assert blob.downloaded == []
    video_call = next(
        c
        for c in board.post_to_topic.await_args_list
        if c.kwargs["items"][0].kind == "video"
    )
    assert len(video_call.kwargs["items"]) == 1


async def test_single_document_message_posts_as_is() -> None:
    board = _board()
    svc = DoctorDeliveryService(board=board, blob=_FakeBlob())
    msg = DeliveryMessage(items=(_doc("only"),), caption="Кровь")
    posted = await svc.deliver(cfg=_CFG, case_id=1, thread_id=5, messages=(msg,))
    assert [p.file_id for p in posted] == ["only"]
    board.post_to_topic.assert_awaited_once()


# ---- fix-1 T8: a photo file_id can never ride inside a documents pack (F2-18) --


def _photo(fid: str, gs: str | None) -> DeliveryItem:
    return DeliveryItem(file_id=fid, kind="photo", size_bytes=10, gs_uri=gs)


async def test_photo_in_document_pack_is_reuploaded_from_gcs() -> None:
    """F2-18 owner: «ПЕРЕЗАЛИТЬ!» — a photo blank entering a documents pack
    rides as a fresh document upload (full quality, one pack)."""
    board = _board()
    blob = _FakeBlob()
    svc = DoctorDeliveryService(board=board, blob=blob)
    msg = DeliveryMessage(
        items=(_photo("photo_1", "gs://b/p1"), _doc("document_2")),
        caption="кровь",
    )

    await svc.deliver(cfg=_CFG, case_id=1, thread_id=7, messages=(msg,))

    assert blob.downloaded == ["gs://b/p1"]  # the photo's bytes were fetched
    sent_items = board.post_to_topic.await_args.kwargs["items"]
    assert all(it.kind == "document" for it in sent_items)
    assert any(it.upload_path for it in sent_items)


async def test_photo_without_gcs_bytes_goes_as_separate_photo_album() -> None:
    """gs_uri NULL (backfill window) → separate photo album, dispatch NEVER
    dies (owner's mandatory fallback)."""
    board = _board()
    svc = DoctorDeliveryService(board=board, blob=_FakeBlob())
    msg = DeliveryMessage(
        items=(_photo("photo_1", None), _doc("document_2")),
        caption="кровь",
    )

    await svc.deliver(cfg=_CFG, case_id=1, thread_id=7, messages=(msg,))

    calls = board.post_to_topic.await_args_list
    assert len(calls) == 2  # document pack + the photo leftover album
    leftover_items = calls[1].kwargs["items"]
    assert [it.kind for it in leftover_items] == ["photo"]


async def test_all_photo_pack_stays_a_native_photo_album() -> None:
    """An all-visual pack (anketa sheets) is Telegram-legal as-is — no
    re-upload, no document album."""
    board = _board()
    blob = _FakeBlob()
    svc = DoctorDeliveryService(board=board, blob=blob)
    msg = DeliveryMessage(
        items=tuple(_photo(f"photo_{i}", f"gs://b/{i}") for i in range(3)),
        caption="анкета",
    )

    await svc.deliver(cfg=_CFG, case_id=1, thread_id=7, messages=(msg,))

    assert blob.downloaded == []
    sent_items = board.post_to_topic.await_args.kwargs["items"]
    assert all(it.kind == "photo" for it in sent_items)


@pytest.mark.parametrize(
    "download_error",
    [
        GoogleAPIError("gcs 503"),
        GoogleAuthError("token refresh"),  # type: ignore[no-untyped-call]
        OSError("disk"),
    ],
)
async def test_photo_download_failure_falls_back_to_photo_album(
    download_error: Exception,
) -> None:
    """Post-work mutation gap: the photo mirror of the video-fallback test —
    each member of the `_resolve_photo` except-tuple must degrade to the
    separate visual album, never abort the whole delivery (F2-18 promise:
    dispatch never dies)."""
    board = _board()
    blob = _FakeBlob()
    blob.download = AsyncMock(  # type: ignore[method-assign]
        side_effect=download_error
    )
    svc = DoctorDeliveryService(board=board, blob=blob)
    msg = DeliveryMessage(
        items=(_photo("photo_1", "gs://b/p1"), _doc("document_2")),
        caption="кровь",
    )

    await svc.deliver(cfg=_CFG, case_id=1, thread_id=7, messages=(msg,))

    calls = board.post_to_topic.await_args_list
    assert len(calls) == 2  # document pack + the photo leftover album
    assert [it.kind for it in calls[1].kwargs["items"]] == ["photo"]
