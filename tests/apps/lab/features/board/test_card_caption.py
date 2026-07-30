"""Unified checklist-card caption renderer (fix-2 T3, design §4.11B/§4.11C)."""

from __future__ import annotations

from collections.abc import Callable

from apps.lab.features.board.intake_render import (
    CAPTION_BUDGET,
    _utf16_len,
    card_caption,
    panel_marks,
)
from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot


def test_marks_from_snapshot(make_lab_send: Callable[..., LabSend]) -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, "Rahmonova Oygul")
    snap = snap.model_copy(
        update={
            "slots": [
                snap.slots[0].model_copy(update={"filled": True, "file_id": "f1"}),
                *snap.slots[1:],
            ]
        }
    )
    block = panel_marks(snap)
    lines = block.split("\n")
    assert lines[0].startswith("✅ ") and lines[1].startswith("⬜ ")
    assert len(lines) == len(snap.slots)


def test_worst_case_caption_fits_budget(make_lab_send: Callable[..., LabSend]) -> None:
    send = make_lab_send(program=LabProgram.SURROGATE_DONOR)
    snap = build_initial_snapshot(LabProgram.SURROGATE_DONOR, "X")
    snap = snap.model_copy(
        update={"slots": [s.model_copy(update={"filled": True}) for s in snap.slots]}
    )
    cap = card_caption(send, snap, expanded=True, manager=None)
    assert _utf16_len(cap) <= CAPTION_BUDGET


def test_overflow_degrades_to_missing_only(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # fix-3 §4.2: with the producer note gone, the manager pseudonym is the
    # free-text field that can still blow the budget — the degrade path is
    # unchanged, only what pushes it over is.
    send = make_lab_send(program=LabProgram.SURROGATE_DONOR)
    snap = build_initial_snapshot(LabProgram.SURROGATE_DONOR, "X")
    snap = snap.model_copy(
        update={
            "slots": [
                snap.slots[0].model_copy(update={"filled": True}),
                *snap.slots[1:],
            ]
        }
    )
    cap = card_caption(send, snap, expanded=True, manager="И" * 2000)
    assert _utf16_len(cap) <= CAPTION_BUDGET
    assert "✅" in cap.split("\n\n")[-1].split("\n")[0]  # collected_short line
    assert cap.count("⬜") == sum(1 for s in snap.slots if not s.filled)
    assert cap.count("✅ ") == 1  # no per-item ✅ lines survive the degrade


def test_arrived_with_nothing_in_yet_shows_an_empty_bar(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # fix-3 §4.17 replaced the «✅ Keldi · ⏳ natijani kutyapmiz» wording: from
    # arrival the card carries the bar, empty until the first result lands.
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    snap = build_initial_snapshot(send.program, "X")
    cap = card_caption(send, snap, expanded=False, manager=None)
    assert "⬜⬜⬜⬜⬜⬜⬜⬜" in cap
    assert "natijani kutyapmiz" not in cap
