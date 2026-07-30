"""Property tests: merge_snapshot_for_program invariants (fix-3 §4.14).

The fixture tests in test_snapshot_merge.py pin hand-picked slot journeys;
this pins the whole surface — every program pair, every fill pattern:
the result always carries EXACTLY the new panel in its own order, a fill
survives iff the new panel still asks for that slot, and merging twice is
the same as merging once.
"""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from apps.lab.features.board.panels import panel_items
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import (
    LabSnapshot,
    build_initial_snapshot,
    merge_snapshot_for_program,
)


def _with_fill_pattern(snap: LabSnapshot, seed: int) -> LabSnapshot:
    """Deterministically fill a subset of slots from a seed bitmask."""
    slots = [
        slot.model_copy(
            update={"filled": True, "file_id": f"f-{i}", "analysis_name": "Qon"}
        )
        if (seed >> i) & 1
        else slot
        for i, slot in enumerate(snap.slots)
    ]
    return snap.model_copy(update={"slots": slots})


@settings(max_examples=200, deadline=None)
@given(
    old=st.sampled_from(list(LabProgram)),
    new=st.sampled_from(list(LabProgram)),
    fill_seed=st.integers(min_value=0, max_value=2**40),
)
def test_merge_yields_exactly_the_new_panel_in_its_order(
    old: LabProgram, new: LabProgram, fill_seed: int
) -> None:
    snap = _with_fill_pattern(build_initial_snapshot(old, "SARTBAEVA M."), fill_seed)
    merged = merge_snapshot_for_program(snap, new)
    assert merged.program is new
    assert [s.panel_item for s in merged.slots] == [i.id for i in panel_items(new)]


@settings(max_examples=200, deadline=None)
@given(
    old=st.sampled_from(list(LabProgram)),
    new=st.sampled_from(list(LabProgram)),
    fill_seed=st.integers(min_value=0, max_value=2**40),
)
def test_a_fill_survives_iff_the_new_panel_still_asks_for_it(
    old: LabProgram, new: LabProgram, fill_seed: int
) -> None:
    snap = _with_fill_pattern(build_initial_snapshot(old, None), fill_seed)
    merged = merge_snapshot_for_program(snap, new)
    old_by_id = {s.panel_item: s for s in snap.slots}
    for slot in merged.slots:
        survivor = old_by_id.get(slot.panel_item)
        if survivor is not None:
            assert slot == survivor  # travels whole — fills are hers
        else:
            assert slot.filled is False  # a new requirement joins empty


@settings(max_examples=100, deadline=None)
@given(
    old=st.sampled_from(list(LabProgram)),
    new=st.sampled_from(list(LabProgram)),
    fill_seed=st.integers(min_value=0, max_value=2**40),
)
def test_merge_is_idempotent(
    old: LabProgram, new: LabProgram, fill_seed: int
) -> None:
    snap = _with_fill_pattern(build_initial_snapshot(old, None), fill_seed)
    once = merge_snapshot_for_program(snap, new)
    assert merge_snapshot_for_program(once, new) == once
