"""fix-6 T2b (owner 2026-07-28): «лаборатория должна знать только что за анализы;
программа и служебная информация про девушку туда попадать не должна».

Her PANEL is legitimate need-to-know and stays. Her PROGRAM never reaches a
lab-facing surface: not the dialog PLACE line, not the intake prompt, not a card
caption or a topic icon. The program keeps deriving the panel INTERNALLY
(`panels.py`) — that is code the lab never sees.
"""

from pathlib import Path

from apps.lab.features.board.intake_render import header_caption
from apps.lab.features.board.render import base_caption
from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.services.lab_intake_service import _build_prompt
from libs.core.timezone import now_tashkent
from libs.telegram.board_card import PROGRAM_EMOJI

_PROGRAM_TOKENS = tuple(m.value for m in LabProgram)


def _send(program: LabProgram) -> LabSend:
    now = now_tashkent()
    return LabSend(
        id=42,
        lab_id=1,
        program=program,
        passport_file_id="p1",
        status=LabSendStatus.ARRIVED,
        board_message_id=None,
        topic_thread_id=None,
        snapshot={},
        created_at=now,
        last_activity_at=now,
    )


def test_the_intake_prompt_never_names_her_program() -> None:
    for program in LabProgram:
        snapshot = build_initial_snapshot(program, "Aziza Karimova")
        prompt = _build_prompt(_send(program), snapshot, "photo", "PHOTO_7")
        for token in _PROGRAM_TOKENS:
            assert token not in prompt, f"the lab intake prompt leaks `{token}`"


def test_lab_card_captions_carry_no_program_glyph() -> None:
    for program in LabProgram:
        snapshot = build_initial_snapshot(program, "Aziza Karimova")
        send = _send(program)
        for caption in (base_caption(send), header_caption(send, snapshot)):
            for glyph in PROGRAM_EMOJI.values():
                assert glyph not in caption, f"a lab caption leaks `{glyph}`"


def test_the_dialog_place_line_names_only_the_girl() -> None:
    # testing.md §27: a source-grep drift-lock beats introspecting the runner.
    src = Path("apps/lab/features/dialog/runner.py").read_text()
    place_lines = [ln for ln in src.splitlines() if "place =" in ln]
    assert place_lines, "the PLACE composition vanished — re-point this guard"
    assert not [ln for ln in place_lines if "program" in ln], (
        "the lab dialog PLACE line still carries her program"
    )


def test_lab_topics_carry_no_program_icon() -> None:
    src = Path("apps/lab/services/board_service.py").read_text()
    assert "PROGRAM_TOPIC_ICON" not in src, (
        "lab topics still paint the program's custom emoji"
    )
