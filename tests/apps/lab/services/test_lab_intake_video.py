"""1a video branch of LabIntakeService — the RAW video is captured (Gemini reads
gs:// natively; no montage here — the montage moved to ClaudeVisionReader). The
video file_id is stored; a missing on-disk path parks; server copies are cleaned."""

from collections.abc import Awaitable, Callable
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from apps.lab.models.enums import FileVerdict, LabProgram
from libs.core.timezone import now_tashkent
from libs.llm.engine.document_reader import DocumentFacts
from libs.vision.prompt import DocType
from tests.apps.lab.services.conftest import _stub_operator_records_trail

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


def _file(path: str) -> SimpleNamespace:
    """Stand-in for aiogram's File (local mode): only `.file_path` is read."""
    return SimpleNamespace(file_path=path)


async def test_video_captured_raw_not_montaged(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._bot.get_file = AsyncMock(return_value=_file("/data/videos/v1.mp4"))

    # A real УЗИ recording: the matcher fills the video slot mechanically.
    svc._prefetcher.claim = AsyncMock(
        return_value=DocumentFacts(
            doc_type=DocType.ULTRASOUND_VIDEO.value, structured={}, parse_ok=True
        )
    )
    ok = await svc.intake_file(
        send_id=sid,
        file_id="v1",
        file_kind="video",
        mime="video/mp4",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    assert ok is True
    # The RAW video (its on-disk path) was captured with its mime — NOT a montage.
    svc._capture.capture_and_classify.assert_awaited_once()
    kw = svc._capture.capture_and_classify.call_args.kwargs
    assert kw["local_path"] == Path("/data/videos/v1.mp4")
    assert kw["mime"] == "video/mp4"
    assert kw["file_id"] == "v1"
    snap = await repo.read_snapshot(sid)
    assert snap.trail[-1].verdict is FileVerdict.ACCEPTED
    assert snap.trail[-1].file_id == "v1"  # the VIDEO id is stored


async def test_empty_file_path_parks_and_retries(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # get_file with no on-disk path (local server misconfigured) is a download
    # failure — under fix-2 §4.11а the journal row is born FIRST, so this now
    # PARKS (queued) and edits the ladder instead of vanishing silently. Never
    # raises; nothing captured.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._bot.get_file = AsyncMock(return_value=_file(""))
    ok = await svc.intake_file(
        send_id=sid,
        file_id="v1",
        file_kind="video",
        mime="video/mp4",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    assert ok is False  # never raised
    svc._capture.capture_and_classify.assert_not_awaited()
    (row,) = await repo.claim_due(now=now_tashkent() + timedelta(seconds=61))
    assert row.file_id == "v1" and row.status == "queued"  # parked, retryable


async def test_photo_server_copy_deleted(
    make_intake_service: Callable[..., Awaitable[Any]],
    tmp_path: Path,
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    # The local server's on-disk copy on the shared volume (absolute path).
    server_copy = tmp_path / "tok" / "photos" / "p1.jpg"
    server_copy.parent.mkdir(parents=True)
    server_copy.write_bytes(b"\xff\xd8 photo")
    svc._bot.get_file = AsyncMock(return_value=_file(str(server_copy)))

    _stub_operator_records_trail(svc, repo, sid, file_id="f1")
    ok = await svc.intake_file(
        send_id=sid,
        file_id="p1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    assert ok is True
    assert not server_copy.exists()  # the server copy was unlinked


async def test_relative_path_server_copy_not_captured(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Cloud mode: get_file returns a RELATIVE path (the conftest default) → there is
    # no on-disk server copy, so the unified `finally` must NEVER unlink it. Pins the
    # `is_absolute()` guard; only the scratch download is cleaned.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    unlinked: list[str] = []
    monkeypatch.setattr(
        "apps.lab.services.lab_intake_service._best_effort_unlink",
        lambda p: unlinked.append(str(p)),
    )

    _stub_operator_records_trail(svc, repo, sid, file_id="f1")
    ok = await svc.intake_file(
        send_id=sid,
        file_id="p1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    assert ok is True
    # the relative cloud path was NEVER captured as a server copy to delete...
    assert not any("rel.jpg" in p for p in unlinked)
    # ...but the scratch download WAS cleaned.
    assert any("lab_intake_" in p for p in unlinked)
