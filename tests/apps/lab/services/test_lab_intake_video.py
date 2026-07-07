"""1a video branch of LabIntakeService — the RAW video is captured (Gemini reads
gs:// natively; no montage here — the montage moved to ClaudeVisionReader). The
video file_id is stored; a missing on-disk path parks; server copies are cleaned."""

from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from apps.lab.models.enums import FileVerdict, LabProgram
from apps.lab.services.slotting import SlotDecision, SlottingInput
from libs.core.timezone import now_tashkent
from libs.llm.engine.claude_process_manager import StreamEvent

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
    item = (await repo.read_snapshot(sid)).slots[0].panel_item
    svc._bot.get_file = AsyncMock(return_value=_file("/data/videos/v1.mp4"))

    async def _op(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        await svc.record(
            send_id=sid,
            inp=SlottingInput(
                file_id="v1",
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                seen_description="UZI",
                is_ultrasound=True,
                decisions=[
                    SlotDecision(panel_item=item, analysis_name="US", parameters=[])
                ],
            ),
            operator_id=9,
        )
        yield StreamEvent(kind="end", text="done")

    svc._operator.send = lambda *a, **k: _op()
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
    svc._capture.capture.assert_awaited_once()
    kw = svc._capture.capture.call_args.kwargs
    assert kw["local_path"] == Path("/data/videos/v1.mp4")
    assert kw["mime"] == "video/mp4"
    assert kw["file_id"] == "v1"
    snap = await repo.read_snapshot(sid)
    assert snap.trail[-1].verdict is FileVerdict.ACCEPTED
    assert snap.trail[-1].file_id == "v1"  # the VIDEO id is stored


async def test_empty_file_path_fails_fast_not_crashes(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # get_file with no on-disk path (local server misconfigured) must fail fast
    # into the catch-all → returns False, never raises. The failure is DURING
    # download, BEFORE capture + journal (Change B/D): nothing was captured, so
    # there is no queue row to park — the error-topic traceback is the record.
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
    svc._capture.capture.assert_not_awaited()
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert not [r for r in rows if r.file_id == "v1"]  # nothing captured to park


async def test_photo_server_copy_deleted(
    make_intake_service: Callable[..., Awaitable[Any]],
    tmp_path: Path,
) -> None:
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await svc._repo.read_snapshot(sid)).slots[0].panel_item
    # The local server's on-disk copy on the shared volume (absolute path).
    server_copy = tmp_path / "tok" / "photos" / "p1.jpg"
    server_copy.parent.mkdir(parents=True)
    server_copy.write_bytes(b"\xff\xd8 photo")
    svc._bot.get_file = AsyncMock(return_value=_file(str(server_copy)))

    async def _op(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        await svc.record(
            send_id=sid,
            inp=SlottingInput(
                file_id="p1",
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                seen_description="blood",
                is_ultrasound=False,
                decisions=[
                    SlotDecision(panel_item=item, analysis_name="CBC", parameters=[])
                ],
            ),
            operator_id=9,
        )
        yield StreamEvent(kind="end", text="done")

    svc._operator.send = lambda *a, **k: _op()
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
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await svc._repo.read_snapshot(sid)).slots[0].panel_item
    unlinked: list[str] = []
    monkeypatch.setattr(
        "apps.lab.services.lab_intake_service._best_effort_unlink",
        lambda p: unlinked.append(str(p)),
    )

    async def _op(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        await svc.record(
            send_id=sid,
            inp=SlottingInput(
                file_id="p1",
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                seen_description="blood",
                is_ultrasound=False,
                decisions=[
                    SlotDecision(panel_item=item, analysis_name="CBC", parameters=[])
                ],
            ),
            operator_id=9,
        )
        yield StreamEvent(kind="end", text="done")

    svc._operator.send = lambda *a, **k: _op()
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
