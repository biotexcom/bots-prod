"""Property tests: progress_bar invariants (fix-3 §4.17).

The card_zones fixture tests pin hand-picked bars; this pins the whole
surface — for any filled/total the bar is exactly 8 cells (or absent when
the panel is empty), one filled slot always lights at least one cell, a
complete collection fills every cell, and more fills never light fewer
cells.
"""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from apps.lab.features.board.intake_render import progress_bar

_CELLS = 8


@settings(max_examples=300, deadline=None)
@given(total=st.integers(min_value=1, max_value=200), data=st.data())
def test_bar_shape_and_edges(total: int, data: st.DataObject) -> None:
    filled = data.draw(st.integers(min_value=0, max_value=total), label="filled")
    bar = progress_bar(filled, total)
    assert len(bar) == _CELLS
    green = bar.count("🟩")
    assert green + bar.count("⬜") == _CELLS
    if filled == 0:
        assert green == 0  # an empty bar is a statement
    else:
        assert green >= 1  # one result must not round to nothing
    if filled == total:
        assert green == _CELLS


@settings(max_examples=200, deadline=None)
@given(total=st.integers(min_value=1, max_value=200), data=st.data())
def test_more_fills_never_light_fewer_cells(total: int, data: st.DataObject) -> None:
    filled = data.draw(st.integers(min_value=0, max_value=total - 1), label="filled")
    before = progress_bar(filled, total).count("🟩")
    after = progress_bar(filled + 1, total).count("🟩")
    assert after >= before


@settings(max_examples=50, deadline=None)
@given(filled=st.integers(min_value=-5, max_value=200))
def test_an_empty_panel_renders_no_bar(filled: int) -> None:
    assert progress_bar(filled, 0) == ""
    assert progress_bar(filled, -1) == ""
