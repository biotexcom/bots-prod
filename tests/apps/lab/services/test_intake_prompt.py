"""Pure unit tests for `_build_prompt` — the operator prompt the LabIntakeService
hands to Claude. Sync (no DB / no async), so kept out of the async-marked
intake-service modules."""

from pathlib import Path

from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.services.lab_intake_service import _build_prompt
from libs.core.timezone import now_tashkent


def _send() -> LabSend:
    now = now_tashkent()
    return LabSend(
        id=42,
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p1",
        status=LabSendStatus.ARRIVED,
        board_message_id=None,
        topic_thread_id=None,
        snapshot={},
        created_at=now,
        last_activity_at=now,
    )


def test_build_prompt_video_branch_echoes_video_id_not_montage() -> None:
    """The video prompt must point read_file at the MONTAGE path yet echo the
    VIDEO file_id (so the reply attaches to the video) and ask for an is_ultrasound
    judgment — the photo branch carries none of that."""
    snap = build_initial_snapshot(LabProgram.DONOR, "Aziza")
    video = _build_prompt(_send(), snap, Path("/tmp/montage.jpg"), "video", "VID_99")
    assert "/tmp/montage.jpg" in video  # read_file target = the montage
    assert "VID_99" in video  # the VIDEO id is echoed, not the montage path
    assert "is_ultrasound" in video and "record_analysis" in video


def test_build_prompt_photo_branch_has_no_ultrasound_question() -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, "Aziza")
    photo = _build_prompt(_send(), snap, Path("/tmp/scratch.bin"), "photo", "PHOTO_7")
    assert "is_ultrasound" not in photo  # photo branch never asks the УЗИ question
    assert "PHOTO_7" in photo
