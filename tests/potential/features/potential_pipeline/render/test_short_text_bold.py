"""S22a §6 — «short» text on list lines must be wrapped in <b>...</b>."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.formatting import (
    _wrap_short,
    format_candidate_state_lines,
)
from potential.features.potential_pipeline.render.idle_line import build_idle_line
from potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState,
    DifTrackState,
    OtherTrackState,
    CokeState,
    PeriodState,
    CokeState,
    PeriodState,
    PeriodTrackState,
)


@pytest.fixture(autouse=True)
def _lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def test_wrap_short_wraps_in_bold_when_text_present() -> None:
    assert _wrap_short("антибиотики", "antibiotik") == "<b>«антибиотики»</b>"


def test_wrap_short_returns_empty_string_when_both_blank() -> None:
    assert _wrap_short("", "") == ""


def test_wrap_short_escapes_html_then_bolds() -> None:
    assert _wrap_short("<x>", "y") == "<b>«&lt;x&gt;»</b>"


def test_wrap_short_uz_branch() -> None:
    _lang_var.set("uz")
    assert _wrap_short("ru-only", "uzbek-text") == "<b>«uzbek-text»</b>"


def _row_with_track_b_short() -> CandidateRow:
    return CandidateRow(
        id=1,
        name="Test",
        pipeline_added_at=datetime(2026, 4, 1),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.TREATMENT,
        sort_key=(0, 0, 0.0, -1),
        period=PeriodState(), coke=CokeState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            substage="treatment",
            treatment_end_date=date(2026, 5, 20),
            short_ru="антибиотики",
            short_uz="antibiotiklar",
        ),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
    )


def test_format_candidate_state_lines_emits_bold_short() -> None:
    lines = format_candidate_state_lines(
        _row_with_track_b_short(), today=date(2026, 5, 15)
    )
    short_lines = [ln for ln in lines if ln.startswith("<b>«")]
    assert short_lines, f"expected bold short line, got {lines}"
    assert short_lines[0] == "<b>«антибиотики»</b>"


def _row_idle_with_closed_negative_b() -> CandidateRow:
    return CandidateRow(
        id=2,
        name="Test",
        pipeline_added_at=datetime(2026, 4, 1),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.IDLE,
        sort_key=(0, 0, 0.0, -2),
        period=PeriodState(), coke=CokeState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            substage="treatment",
            closed_at=date(2026, 4, 1),
            short_ru="не лечилась",
            short_uz="davolanmadi",
            treatment_end_date=date(2026, 4, 1),
        ),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
    )


def test_build_idle_line_emits_bold_short() -> None:
    _, short = build_idle_line(
        _row_idle_with_closed_negative_b(), today=date(2026, 5, 15)
    )
    assert short == "<b>«не лечилась»</b>"
