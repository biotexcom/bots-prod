"""Property test: card_caption NEVER exceeds CAPTION_BUDGET for any input.

The caption-budget invariant is a hard guarantee — Telegram rejects an
over-1024-UTF-16-unit caption, which would surface as a silent edit failure on
the board / pinned card. The hand-picked worst-case tests in test_card_caption.py
pin two points; this pins the whole surface (all programs, any note length, any
fill pattern, collapsed and expanded).
"""

from __future__ import annotations

from collections.abc import Callable

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from apps.lab.features.board.intake_render import (
    CAPTION_BUDGET,
    _utf16_len,
    card_caption,
)
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot


@settings(
    max_examples=300,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    program=st.sampled_from(list(LabProgram)),
    note_len=st.integers(min_value=0, max_value=4000),
    # item 14 surface: HTML escape INFLATES the note (&→&amp; ×5 UTF-16 units)
    # and the manager line adds <b>…</b> + its own escaped free text.
    note_char=st.sampled_from("Ж<>&"),
    manager=st.one_of(st.none(), st.text(alphabet="Иv<>&", max_size=64)),
    expanded=st.booleans(),
    fill_seed=st.integers(min_value=0, max_value=2**16),
)
def test_card_caption_never_exceeds_budget(
    make_lab_send: Callable[..., LabSend],
    program: LabProgram,
    note_len: int,
    note_char: str,
    manager: str | None,
    expanded: bool,
    fill_seed: int,
) -> None:
    send = make_lab_send(
        program=program.value,
        status="arrived",
        note_uz=note_char * note_len,
    )
    snap = build_initial_snapshot(program, "Familiya Ism")
    new_slots = [
        s.model_copy(update={"filled": bool(fill_seed >> i & 1)})
        for i, s in enumerate(snap.slots)
    ]
    snap = snap.model_copy(update={"slots": new_slots})
    cap = card_caption(send, snap, expanded=expanded, manager=manager)
    assert _utf16_len(cap) <= CAPTION_BUDGET, (
        f"OVERFLOW {_utf16_len(cap)} > {CAPTION_BUDGET} "
        f"program={program} note_len={note_len} note_char={note_char!r} "
        f"manager={manager!r} expanded={expanded}"
    )
