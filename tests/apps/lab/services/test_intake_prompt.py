"""Pure unit tests for `_build_prompt` — the operator prompt the LabIntakeService
hands to Claude. Sync (no DB / no async), so kept out of the async-marked
intake-service modules."""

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


def test_build_prompt_video_branch_echoes_video_id_and_asks_read_file() -> None:
    """1a: the prompt no longer names a disk path — read_file resolves the file by
    the code-supplied file_id. The video branch still echoes the VIDEO file_id and
    asks for an is_ultrasound judgment; the photo branch carries none of that."""
    snap = build_initial_snapshot(LabProgram.DONOR, "Aziza")
    video = _build_prompt(_send(), snap, "video", "VID_99")
    assert "read_file" in video  # the operator reads via the MCP tool, not a path
    assert "/tmp" not in video  # NO disk path embedded anymore
    assert "VID_99" in video  # the VIDEO id is echoed
    assert "is_ultrasound" in video and "record_analysis" in video


def test_build_prompt_photo_branch_has_no_ultrasound_question() -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, "Aziza")
    photo = _build_prompt(_send(), snap, "photo", "PHOTO_7")
    assert "is_ultrasound" not in photo  # photo branch never asks the УЗИ question
    assert "PHOTO_7" in photo
    assert "read_file" in photo


def test_build_prompt_final_check_branch_asks_mark_collected() -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, "Aziza")
    final = _build_prompt(_send(), snap, "final_check", None)
    assert "mark_collected" in final
    assert "read_file" not in final  # no file to read on the final completeness turn
