"""GcsReconciler (1d Task 20 / §D-4.15): re-upload rows left with gs_uri=NULL
after a GCS failure + the nightly orphan-blob sweep (generation-guarded)."""

from __future__ import annotations

import dataclasses
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import structlog
from aiogram.exceptions import TelegramBadRequest

from libs.files.model import FileRecord
from libs.files.reconcile import GcsReconciler
from libs.models.enums import FileCategory, FileSource


def _row(**over: object) -> FileRecord:
    base = FileRecord(
        id=5,
        contact_id=101,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="F1",
        gs_uri=None,
        content_hash="h",
        mime="application/pdf",
        size_bytes=5,
        source=FileSource.LAB,
        created_by=9,
    )
    return dataclasses.replace(base, **over)  # type: ignore[arg-type]


def _reconciler(
    rows: list[FileRecord],
) -> tuple[GcsReconciler, AsyncMock, AsyncMock, AsyncMock]:
    repo = AsyncMock()
    repo.unuploaded.return_value = rows
    repo.gs_uris_chunk.return_value = []
    blob = AsyncMock()
    blob.put_file.return_value = "gs://b/test/contact_101/1_F1.pdf"
    blob.list_keys.return_value = []
    blob.delete_key.return_value = True
    bot = AsyncMock()
    bot.get_file.return_value = MagicMock(file_path="documents/x.pdf")

    async def _download(file: object, destination: str) -> None:
        Path(destination).write_bytes(b"data")

    bot.download.side_effect = _download
    return GcsReconciler(bot=bot, blob=blob, repo=repo, env="test"), repo, blob, bot


async def test_reupload_patches_row() -> None:
    svc, repo, blob, _bot = _reconciler([_row()])
    healed = await svc.reupload_once()
    assert healed == 1
    key = blob.put_file.call_args.kwargs["key"]
    assert key.startswith("test/contact_101/")
    assert key.endswith("_F1.pdf")
    repo.set_gs_uri.assert_awaited_once_with(5, blob.put_file.return_value)


async def test_reupload_expired_file_skips_warn() -> None:
    svc, repo, _blob, bot = _reconciler([_row()])
    bot.get_file.side_effect = TelegramBadRequest(
        method=MagicMock(), message="file not found"
    )
    with structlog.testing.capture_logs() as logs:
        healed = await svc.reupload_once()
    assert healed == 0
    repo.set_gs_uri.assert_not_awaited()
    assert any(e["event"] == "gcs_reupload_file_gone" for e in logs)


async def test_reupload_row_isolation() -> None:
    # One broken row must not stop the rest of the batch.
    svc, repo, blob, _bot = _reconciler([_row(id=1), _row(id=2, telegram_file_id="F2")])
    blob.put_file.side_effect = [RuntimeError("gcs down"), "gs://b/k2"]
    with structlog.testing.capture_logs() as logs:
        healed = await svc.reupload_once()
    assert healed == 1
    repo.set_gs_uri.assert_awaited_once_with(2, "gs://b/k2")
    assert any(e["event"] == "gcs_reupload_row_failed" for e in logs)


def _epoch(dt: datetime) -> int:
    return int(dt.timestamp())


async def test_orphan_older_24h_deleted_with_generation() -> None:
    old_ts = _epoch(datetime(2026, 7, 1, tzinfo=UTC))
    svc, _repo, blob, _bot = _reconciler([])
    blob.list_keys.return_value = [(f"test/contact_1/{old_ts}_F9.pdf", 777)]
    deleted = await svc.sweep_orphans_once()
    assert deleted == 1
    blob.delete_key.assert_awaited_once_with(
        f"test/contact_1/{old_ts}_F9.pdf", generation=777
    )


async def test_orphan_in_db_kept() -> None:
    old_ts = _epoch(datetime(2026, 7, 1, tzinfo=UTC))
    key = f"test/contact_1/{old_ts}_F9.pdf"
    svc, repo, blob, _bot = _reconciler([])
    blob.list_keys.return_value = [(key, 777)]
    repo.gs_uris_chunk.side_effect = [[(10, f"gs://bucket/{key}")], []]
    deleted = await svc.sweep_orphans_once()
    assert deleted == 0
    blob.delete_key.assert_not_awaited()


async def test_orphan_young_kept() -> None:
    from libs.core.timezone import now_tashkent

    young_ts = _epoch(now_tashkent())
    svc, _repo, blob, _bot = _reconciler([])
    blob.list_keys.return_value = [(f"test/contact_1/{young_ts}_F9.pdf", 777)]
    deleted = await svc.sweep_orphans_once()
    assert deleted == 0


async def test_unparseable_key_kept_conservative() -> None:
    svc, _repo, blob, _bot = _reconciler([])
    blob.list_keys.return_value = [("test/manual-upload/readme.txt", 1)]
    deleted = await svc.sweep_orphans_once()
    assert deleted == 0
    blob.delete_key.assert_not_awaited()


async def test_412_survives() -> None:
    old_ts = _epoch(datetime(2026, 7, 1, tzinfo=UTC))
    svc, _repo, blob, _bot = _reconciler([])
    blob.list_keys.return_value = [(f"test/contact_1/{old_ts}_F9.pdf", 777)]
    blob.delete_key.return_value = False  # PreconditionFailed — re-written
    deleted = await svc.sweep_orphans_once()
    assert deleted == 0


def test_fileref_has_no_size() -> None:
    from dataclasses import fields

    from libs.vision.reader import FileRef

    # §D-4.15/F1: `size` was unused and fabricated 0 on the DB path — dropped
    # (the files.size_bytes COLUMN is untouched).
    assert "size" not in {f.name for f in fields(FileRef)}
