"""Capture step 5 — auto-classification (1d Task 18): hash-dedup copies the
label without a model call; classification is fire-and-forget and NEVER
blocks/parks capture; classifier=None = off."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock

from libs.files.capture import FileCaptureService, drain_pending_classifications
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


def _deps(tmp_path: Path) -> tuple[Path, AsyncMock, AsyncMock, AsyncMock]:
    f = tmp_path / "x.pdf"
    f.write_bytes(b"hello")
    repo = AsyncMock()
    repo.insert.return_value = _record()
    repo.category_by_hash.return_value = None
    blob = AsyncMock()
    blob.put_file.return_value = "gs://b/test/contact_unassigned/1_F1.pdf"
    classifier = AsyncMock()
    classifier.classify.return_value = FileCategory.PASSPORT
    return f, repo, blob, classifier


async def _capture(svc: FileCaptureService, f: Path) -> None:
    await svc.capture(
        local_path=f,
        file_id="F1",
        source=FileSource.LAB,
        contact_id=101,
        created_by=9,
        mime="application/pdf",
    )
    await drain_pending_classifications()


async def test_classify_happy_sets_category(tmp_path: Path) -> None:
    f, repo, blob, classifier = _deps(tmp_path)
    svc = FileCaptureService(repo, blob, env="test", classifier=classifier)
    await _capture(svc, f)
    classifier.classify.assert_awaited_once()
    assert classifier.classify.await_args.kwargs["gs_uri"].startswith("gs://")
    repo.set_category.assert_awaited_once_with(5, FileCategory.PASSPORT)


async def test_dedup_copies_category_without_model_call(tmp_path: Path) -> None:
    f, repo, blob, classifier = _deps(tmp_path)
    repo.category_by_hash.return_value = FileCategory.ANALYSIS_FORM
    svc = FileCaptureService(repo, blob, env="test", classifier=classifier)
    await _capture(svc, f)
    classifier.classify.assert_not_awaited()
    repo.set_category.assert_awaited_once_with(5, FileCategory.ANALYSIS_FORM)


async def test_capture_never_blocks_on_classifier_crash(tmp_path: Path) -> None:
    f, repo, blob, classifier = _deps(tmp_path)
    classifier.classify.side_effect = RuntimeError("vertex down")
    svc = FileCaptureService(repo, blob, env="test", classifier=classifier)
    ref = await svc.capture(
        local_path=f,
        file_id="F1",
        source=FileSource.LAB,
        contact_id=101,
        created_by=9,
        mime="application/pdf",
    )
    assert ref.file_id == "F1"  # capture untouched
    await drain_pending_classifications()  # the task died logged, not raised


async def test_no_classifier_noop(tmp_path: Path) -> None:
    f, repo, blob, _classifier = _deps(tmp_path)
    svc = FileCaptureService(repo, blob, env="test")  # classifier off
    await _capture(svc, f)
    repo.set_category.assert_not_awaited()


async def test_no_gs_uri_skips_classification(tmp_path: Path) -> None:
    from google.api_core.exceptions import GoogleAPIError

    f, repo, blob, classifier = _deps(tmp_path)
    blob.put_file.side_effect = GoogleAPIError("gcs down")
    svc = FileCaptureService(repo, blob, env="test", classifier=classifier)
    await _capture(svc, f)
    classifier.classify.assert_not_awaited()  # nothing in GCS to read


# -- f8b capture_and_classify (C12): AWAITED label, no fire-and-forget --------


async def test_capture_and_classify_returns_row_id_and_category(
    tmp_path: Path,
) -> None:
    f, repo, blob, classifier = _deps(tmp_path)
    svc = FileCaptureService(repo, blob, env="test", classifier=classifier)
    ref, row_id, category = await svc.capture_and_classify(
        local_path=f,
        file_id="F1",
        source=FileSource.DOCTOR,
        contact_id=101,
        created_by=9,
        mime="application/pdf",
    )
    assert ref.file_id == "F1"
    assert row_id == 5  # the inserted files-row id
    assert category is FileCategory.PASSPORT  # awaited, not fire-and-forget
    repo.set_category.assert_awaited_once_with(5, FileCategory.PASSPORT)


async def test_capture_and_classify_dedups_by_hash(tmp_path: Path) -> None:
    f, repo, blob, classifier = _deps(tmp_path)
    repo.category_by_hash.return_value = FileCategory.ANALYSIS_FORM
    svc = FileCaptureService(repo, blob, env="test", classifier=classifier)
    _ref, _row_id, category = await svc.capture_and_classify(
        local_path=f,
        file_id="F1",
        source=FileSource.DOCTOR,
        contact_id=101,
        created_by=9,
        mime="application/pdf",
    )
    classifier.classify.assert_not_awaited()
    assert category is FileCategory.ANALYSIS_FORM


async def test_capture_and_classify_classifier_none_is_unclassified(
    tmp_path: Path,
) -> None:
    f, repo, blob, _classifier = _deps(tmp_path)
    svc = FileCaptureService(repo, blob, env="test")  # classifier off
    _ref, _row_id, category = await svc.capture_and_classify(
        local_path=f,
        file_id="F1",
        source=FileSource.DOCTOR,
        contact_id=101,
        created_by=9,
        mime="application/pdf",
    )
    assert category is FileCategory.UNCLASSIFIED
