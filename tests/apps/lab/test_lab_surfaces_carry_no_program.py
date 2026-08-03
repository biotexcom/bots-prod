"""fix-6 T2b (owner 2026-07-28): «лаборатория должна знать только что за анализы;
программа и служебная информация про девушку туда попадать не должна».

Her PANEL is legitimate need-to-know and stays. Her PROGRAM never reaches the
lab operator's PROMPT — not the dialog PLACE line, not the intake STATE — so the
brain can never name it. The program keeps deriving the panel INTERNALLY
(`panels.py`), code the lab never sees.

SCOPE, narrowed by the owner on 2026-07-28: the per-program GLYPH on board cards
and topic icons was reverted at his word — lab STAFF see it again. Only the
brain-facing prompt surfaces are guarded here.
"""

from pathlib import Path

from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from libs.core.timezone import now_tashkent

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


def test_the_lab_perception_prompt_never_names_her_program() -> None:
    """lab-one §4.13: the intake PROMPT that used to be built per file is gone —
    intake no longer talks to a brain. What the eye now reads is the lab
    perception contract, and it must not leak her program either (T2b)."""
    from libs.vision.prompt import LAB_PERCEPTION_PROMPT

    for token in _PROGRAM_TOKENS:
        assert token not in LAB_PERCEPTION_PROMPT, (
            f"the lab perception prompt leaks `{token}`"
        )


def test_the_dialog_place_line_names_only_the_girl() -> None:
    # testing.md §27: a source-grep drift-lock beats introspecting the runner.
    src = Path("apps/lab/features/dialog/runner.py").read_text()
    place_lines = [ln for ln in src.splitlines() if "place =" in ln]
    assert place_lines, "the PLACE composition vanished — re-point this guard"
    assert not [ln for ln in place_lines if "program" in ln], (
        "the lab dialog PLACE line still carries her program"
    )
