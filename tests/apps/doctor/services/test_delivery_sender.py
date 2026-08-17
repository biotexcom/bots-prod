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
    LOCAL_UPLOAD_CAP_BYTES,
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


def _doc_no_gs(fid: str) -> DeliveryItem:
    return DeliveryItem(file_id=fid, kind="document", size_bytes=10, gs_uri=None)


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

    assert blob.downloaded == ["gs://d"]  # the doc is fetched to be renamed…
    assert "gs://v" not in blob.downloaded  # …the oversize video never is
    # two post_to_topic calls: the documents album FIRST, then the fallback
    # video alone — the video closes the list (owner 2026-08-17), never opens it
    calls = board.post_to_topic.await_args_list
    assert [i.file_id for i in calls[0].kwargs["items"]] == ["b1"]
    video_call = calls[-1]
    assert [i.kind for i in video_call.kwargs["items"]] == ["video"]  # alone, last


async def test_a_raised_cap_lets_the_big_video_ride_in_the_album() -> None:
    # Behind a local Bot API server the provider hands the 2000 MB cap in — the
    # same 200 MB clip that falls back on the cloud API now re-uploads and rides
    # INSIDE the documents album (owner 2026-08-17: one continuous list).
    board = _board()
    blob = _FakeBlob()
    svc = DoctorDeliveryService(
        board=board, blob=blob, upload_cap_bytes=LOCAL_UPLOAD_CAP_BYTES
    )
    msg = DeliveryMessage(
        items=(_doc("b1"), _video(200 * 1024 * 1024, "gs://v")),
        caption="",
        carries_video=True,
    )
    await svc.deliver(cfg=_CFG, case_id=1, thread_id=5, messages=(msg,))

    assert "gs://v" in blob.downloaded
    calls = board.post_to_topic.await_args_list
    assert len(calls) == 1  # ONE album — no separate video message
    items = calls[0].kwargs["items"]
    assert [i.file_id for i in items] == ["b1", "vid"]
    assert items[-1].upload_path is not None  # fresh upload, not a file_id
    assert items[-1].kind == "document"  # album transport kind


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

    assert blob.downloaded == ["gs://v", "gs://d"]  # in-cap video + the blank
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
    assert blob.downloaded == ["gs://d"]  # the blank only — the video has no gs
    video_call = next(
        c
        for c in board.post_to_topic.await_args_list
        if c.kwargs["items"][0].kind == "video"
    )
    assert len(video_call.kwargs["items"]) == 1


async def test_a_single_document_is_reuploaded_with_its_panel_filename() -> None:
    """fix-4 F2-55-доп-2: the lone-file shortcut is gone. It posted the raw
    `file_id`, and a `file_id` cannot be renamed — so exactly the packs a doctor
    scrolls most (one blank per position) kept the lab's «Результаты (3).pdf»."""
    board = _board()
    blob = _FakeBlob()
    svc = DoctorDeliveryService(board=board, blob=blob)
    item = DeliveryItem(
        file_id="only",
        kind="document",
        size_bytes=10,
        gs_uri="gs://d",
        label_ru="Группа крови + резус-фактор",
        display_filename="Группа крови + резус-фактор.pdf",
    )
    posted = await svc.deliver(
        cfg=_CFG,
        case_id=1,
        thread_id=5,
        messages=(DeliveryMessage(items=(item,), caption="Кровь"),),
    )

    assert [p.file_id for p in posted] == ["only"]
    board.post_to_topic.assert_awaited_once()
    sent = board.post_to_topic.await_args.kwargs["items"][0]
    assert sent.upload_path is not None
    assert sent.display_filename == "Группа крови + резус-фактор.pdf"


async def test_a_text_only_message_never_touches_storage() -> None:
    # The ф6 doctor-1 supplement carries no files — it must not open a temp dir
    # or reach GCS on the universal-resolve path.
    board = _board()
    blob = _FakeBlob()
    svc = DoctorDeliveryService(board=board, blob=blob)
    await svc.deliver(
        cfg=_CFG,
        case_id=1,
        thread_id=5,
        messages=(DeliveryMessage(items=(), caption="Заключение 1-го врача"),),
    )
    assert blob.downloaded == []
    assert board.post_to_topic.await_args.kwargs["caption"] == "Заключение 1-го врача"


async def test_an_unresolvable_lone_file_still_ships_with_its_caption() -> None:
    # The degrade path of the removed shortcut: no gs_uri → the original
    # file_id goes out, unrenamed, and the caption is NOT lost with it.
    board = _board()
    svc = DoctorDeliveryService(board=board, blob=_FakeBlob())
    msg = DeliveryMessage(items=(_doc_no_gs("only"),), caption="Кровь")
    posted = await svc.deliver(cfg=_CFG, case_id=1, thread_id=5, messages=(msg,))
    assert [p.file_id for p in posted] == ["only"]
    assert board.post_to_topic.await_args.kwargs["caption"] == "Кровь"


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

    # fix-4: BOTH are fetched — every delivered file is re-uploaded to be named
    assert blob.downloaded == ["gs://b/p1", "gs://d"]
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


async def test_an_all_photo_pack_is_reuploaded_so_its_pages_can_be_named() -> None:
    """fix-4 F2-55-доп-2 RETIRES the «all-visual packs ride as-is» shortcut.

    A photo carries no filename at all, and the owner's own rename list ends
    with «Анкета — лист 1.jpg» — so the questionnaire sheets must go as named
    documents. «ТЕХНИЧЕСКОЕ: пересылка по file_id имя не меняет — для чистых
    имён файлы при отправке врачу перезаливаются байтами с новым именем.»"""
    board = _board()
    blob = _FakeBlob()
    svc = DoctorDeliveryService(board=board, blob=blob)
    msg = DeliveryMessage(
        items=tuple(
            DeliveryItem(
                file_id=f"photo_{i}",
                kind="photo",
                size_bytes=10,
                gs_uri=f"gs://b/{i}",
                label_ru="Анкета",
                display_filename=f"Анкета — лист {i + 1}.jpg",
            )
            for i in range(3)
        ),
        caption="анкета",
    )

    await svc.deliver(cfg=_CFG, case_id=1, thread_id=7, messages=(msg,))

    assert blob.downloaded == ["gs://b/0", "gs://b/1", "gs://b/2"]
    sent_items = board.post_to_topic.await_args.kwargs["items"]
    assert all(it.upload_path is not None for it in sent_items)
    assert [it.display_filename for it in sent_items] == [
        "Анкета — лист 1.jpg",
        "Анкета — лист 2.jpg",
        "Анкета — лист 3.jpg",
    ]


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


@pytest.mark.parametrize(
    "download_error",
    [
        GoogleAPIError("gcs 503"),
        GoogleAuthError("token refresh"),  # type: ignore[no-untyped-call]
        OSError("disk"),
    ],
)
async def test_document_download_failure_ships_unrenamed(
    download_error: Exception,
) -> None:
    """fix-4 post-work coverage gap: the DOCUMENT mirror of the photo/video
    fallback tests — each member of the except-tuple degrades to the raw
    `file_id` in the SAME album (never the photo-leftover route, never an
    aborted dispatch), and the fallback is paged at WARNING."""
    import structlog

    board = _board()
    blob = _FakeBlob()
    blob.download = AsyncMock(  # type: ignore[method-assign]
        side_effect=download_error
    )
    svc = DoctorDeliveryService(board=board, blob=blob)
    msg = DeliveryMessage(items=(_doc("d1"), _doc("d2")), caption="Кровь")

    with structlog.testing.capture_logs() as logs:
        await svc.deliver(cfg=_CFG, case_id=1, thread_id=7, messages=(msg,))

    board.post_to_topic.assert_awaited_once()  # ONE album, nothing rerouted
    sent = board.post_to_topic.await_args.kwargs["items"]
    assert [it.file_id for it in sent] == ["d1", "d2"]
    assert all(it.upload_path is None for it in sent)  # raw ids, un-renamed
    fallback = [e for e in logs if e["event"] == "doctor_delivery_document_fallback"]
    assert [e["reason"] for e in fallback] == ["download_failed", "download_failed"]
    assert all(e["log_level"] == "warning" for e in fallback)
