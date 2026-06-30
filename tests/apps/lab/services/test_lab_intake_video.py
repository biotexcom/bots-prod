"""LAB2b video branch of LabIntakeService — montage feeds the operator (video
file_id stored, not the montage), ffmpeg-failure parks."""

from collections.abc import AsyncIterator, Awaitable, Callable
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
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


def _file(path: str) -> SimpleNamespace:
    """Stand-in for aiogram's File (local mode): only `.file_path` is read."""
    return SimpleNamespace(file_path=path)


async def test_video_montage_feeds_operator(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await repo.read_snapshot(sid)).slots[0].panel_item
    # A real on-disk montage (extract_montage always writes one) so the byte-size
    # log line can stat it; the service deletes it in `finally`.
    montage = tmp_path / "lab_montage_test.jpg"
    montage.write_bytes(b"\xff\xd8\xff montage")
    monkeypatch.setattr(
        "apps.lab.services.lab_intake_service.extract_montage",
        AsyncMock(return_value=montage),
    )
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
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    assert ok is True
    snap = await repo.read_snapshot(sid)
    assert snap.trail[-1].verdict is FileVerdict.ACCEPTED
    assert snap.trail[-1].file_id == "v1"  # the VIDEO id is stored, not the montage


async def test_ffmpeg_failure_parks_for_retry(
    make_intake_service: Callable[..., Awaitable[Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    from apps.lab.services.video_frames import VideoExtractError

    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._bot.get_file = AsyncMock(return_value=_file("/data/videos/v1.mp4"))
    monkeypatch.setattr(
        "apps.lab.services.lab_intake_service.extract_montage",
        AsyncMock(side_effect=VideoExtractError("ffmpeg exit 1")),
    )
    ok = await svc.intake_file(
        send_id=sid,
        file_id="v1",
        file_kind="video",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    assert ok is False
    rows = await repo.claim_due(now=now_tashkent())
    assert any(r.file_id == "v1" for r in rows)  # parked, not crashed


async def test_empty_file_path_parks_not_crashes(
    make_intake_service: Callable[..., Awaitable[Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    # get_file with no on-disk path (local server misconfigured) must fail fast
    # into the catch-all → parked, never fed as Path("") to ffmpeg.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._bot.get_file = AsyncMock(return_value=_file(""))
    extract = AsyncMock()
    monkeypatch.setattr("apps.lab.services.lab_intake_service.extract_montage", extract)
    ok = await svc.intake_file(
        send_id=sid,
        file_id="v1",
        file_kind="video",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    # ok is False = parked for retry (the catch-all → _park_unexpected path is
    # DB-asserted by test_ffmpeg_failure_parks_for_retry — same exit). The unique
    # claim here is the fail-fast: ffmpeg is never reached with an empty path.
    assert ok is False
    extract.assert_not_awaited()


async def test_photo_server_copy_deleted(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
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
    # `is_absolute()` guard against a removal that would capture + unlink a
    # CWD-relative path (only the scratch download is cleaned).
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
