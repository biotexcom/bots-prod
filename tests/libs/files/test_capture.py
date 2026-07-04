"""FileCaptureService — unconditional row + streamed GCS put (mocked repo/blob)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock

from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import RefreshError

from libs.files.capture import FileCaptureService
from libs.files.model import FileRecord
from libs.models.enums import FileCategory, FileSource


def _record(**over: object) -> FileRecord:
    import dataclasses

    base = FileRecord(
        id=5,
        contact_id=None,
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


async def test_capture_writes_row_uploads_and_returns_fileref(tmp_path: Path) -> None:
    f = tmp_path / "x.pdf"
    f.write_bytes(b"hello")
    repo = AsyncMock()
    repo.insert.return_value = _record(id=5, telegram_file_id="F1", size_bytes=5)
    blob = AsyncMock()
    blob.put_file.return_value = "gs://b/test/contact_unassigned/1_F1.pdf"
    svc = FileCaptureService(repo, blob, env="test")
    ref = await svc.capture(
        local_path=f,
        file_id="F1",
        source=FileSource.LAB,
        contact_id=None,
        created_by=9,
        mime="application/pdf",
    )
    assert ref.gs_uri is not None
    assert ref.gs_uri.startswith("gs://")
    assert ref.file_id == "F1"
    assert ref.size == 5
    repo.insert.assert_awaited_once()
    blob.put_file.assert_awaited_once()
    repo.set_gs_uri.assert_awaited_once_with(5, ref.gs_uri)
    key = blob.put_file.call_args.kwargs["key"]
    assert key.startswith("test/contact_unassigned/")


async def test_capture_uses_contact_prefix_when_present(tmp_path: Path) -> None:
    f = tmp_path / "x.pdf"
    f.write_bytes(b"hi")
    repo = AsyncMock()
    repo.insert.return_value = _record(contact_id=42)
    blob = AsyncMock()
    blob.put_file.return_value = "gs://b/test/contact_42/1_F1.pdf"
    svc = FileCaptureService(repo, blob, env="test")
    await svc.capture(
        local_path=f,
        file_id="F1",
        source=FileSource.LAB,
        contact_id=42,
        created_by=9,
        mime="application/pdf",
    )
    key = blob.put_file.call_args.kwargs["key"]
    assert key.startswith("test/contact_42/")


async def test_capture_survives_gcs_failure(tmp_path: Path) -> None:
    f = tmp_path / "x.pdf"
    f.write_bytes(b"hi")
    repo = AsyncMock()
    repo.insert.return_value = _record(
        id=6, telegram_file_id="F", mime=None, size_bytes=2
    )
    blob = AsyncMock()
    blob.put_file.side_effect = GoogleAPIError("gcs down")
    svc = FileCaptureService(repo, blob, env="test")
    ref = await svc.capture(
        local_path=f,
        file_id="F",
        source=FileSource.LAB,
        contact_id=None,
        created_by=1,
        mime="application/pdf",
    )
    assert ref.gs_uri is None  # row still written; second source = telegram_file_id
    repo.insert.assert_awaited_once()
    repo.set_gs_uri.assert_not_awaited()


async def test_capture_survives_auth_error(tmp_path: Path) -> None:
    # A rotated/expired SA key raises RefreshError (GoogleAuthError, NOT a
    # GoogleAPIError subclass) — capture must STILL degrade, never raise into intake.
    f = tmp_path / "x.pdf"
    f.write_bytes(b"hi")
    repo = AsyncMock()
    repo.insert.return_value = _record(
        id=7, telegram_file_id="F", mime=None, size_bytes=2
    )
    blob = AsyncMock()
    blob.put_file.side_effect = RefreshError("SA key expired")  # type: ignore[no-untyped-call]
    svc = FileCaptureService(repo, blob, env="test")
    ref = await svc.capture(
        local_path=f,
        file_id="F",
        source=FileSource.LAB,
        contact_id=None,
        created_by=1,
        mime="application/pdf",
    )
    assert ref.gs_uri is None
    repo.insert.assert_awaited_once()
    repo.set_gs_uri.assert_not_awaited()
