"""S18a — format_candidate_state_lines uses list_visible_tracks exclusivity."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime, timedelta

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.formatting import (
    format_candidate_state_lines,
)
from potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    DifTrackState,
    OtherTrackState,
    PeriodTrackState,
)

TODAY = date(2026, 5, 6)


@pytest.fixture(autouse=True)
def _reset_lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _row(
    *,
    track_a: PeriodTrackState | None = None,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    mode: CardMode = CardMode.NORMAL,
    group: PriorityGroup = PriorityGroup.NEW,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="X",
        pipeline_added_at=datetime(2026, 4, 1),
        track_a=track_a or PeriodTrackState(),
        track_b=track_b or AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
        final=None,
        card_mode=mode,
        priority_group=group,
        sort_key=(0, 0, 0.0, 0),
    )


def test_new_returns_emoji_only() -> None:
    row = _row(group=PriorityGroup.NEW)
    lines = format_candidate_state_lines(row, today=TODAY)
    assert lines == ["🆕"]


def test_idle_returns_idle_line() -> None:
    row = _row(
        track_a=PeriodTrackState(
            period_kind=PeriodKind.CANCELLED, closed_at=date(2026, 4, 12)
        ),
        group=PriorityGroup.IDLE,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "💤" in lines[0]


def test_c_active_hides_a_and_b() -> None:
    row = _row(
        track_a=PeriodTrackState(
            period_kind=PeriodKind.STARTED,
            coke_kind=CokeKind.ACTIVE,
            coke_day=10,
            coke_start=TODAY - timedelta(days=9),
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=TODAY + timedelta(days=5),
        ),
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE, end_date=TODAY + timedelta(days=10)
        ),
        mode=CardMode.OTHER_ACTIVE,
        group=PriorityGroup.OTHER,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "🔖" in lines[0]
    assert "💊" not in lines[0]
    assert "🧪" not in lines[0]


def test_a_and_b_parallel_two_lines() -> None:
    row = _row(
        track_a=PeriodTrackState(
            period_kind=PeriodKind.STARTED,
            coke_kind=CokeKind.ACTIVE,
            coke_day=10,
            coke_start=TODAY - timedelta(days=9),
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_end_date=TODAY + timedelta(days=5),
        ),
        group=PriorityGroup.TREATMENT,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 2


def test_determining_track_first_in_lines() -> None:
    row = _row(
        track_a=PeriodTrackState(
            period_kind=PeriodKind.STARTED,
            coke_kind=CokeKind.ACTIVE,
            coke_day=10,
            coke_start=TODAY - timedelta(days=9),
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_end_date=TODAY + timedelta(days=5),
        ),
        group=PriorityGroup.TREATMENT,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert "🤒" in lines[0]
    assert "💊" in lines[1]


def test_rejected_mode_shows_normal_tracks() -> None:
    row = _row(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE, closed_at=TODAY - timedelta(days=5)
        ),
        mode=CardMode.REJECTED,
        group=PriorityGroup.IDLE,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert "🔴" not in lines[0]
    assert "💤" in lines[0]


# --- S19b §12: «short» text appended after track lines ---


def test_treatment_active_appends_short_line() -> None:
    row = _row(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_end_date=TODAY + timedelta(days=5),
            short_ru="антибиотики",
            short_uz="antibiotiklar",
        ),
        group=PriorityGroup.TREATMENT,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 2
    assert "🤒" in lines[0]
    assert lines[1] == "<b>«антибиотики»</b>"


def test_treatment_active_no_short_no_extra_line() -> None:
    row = _row(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_end_date=TODAY + timedelta(days=5),
        ),
        group=PriorityGroup.TREATMENT,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "🤒" in lines[0]


def test_other_active_appends_short_line() -> None:
    row = _row(
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            end_date=TODAY + timedelta(days=10),
            description_ru="ГВ",
            description_uz="GV",
        ),
        mode=CardMode.OTHER_ACTIVE,
        group=PriorityGroup.OTHER,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 2
    assert "🔖" in lines[0]
    assert lines[1] == "<b>«ГВ»</b>"


def test_dif_rescheduled_appends_short_line() -> None:
    row = _row(
        track_d=DifTrackState(
            dif_phase="rescheduled",
            dif_date=TODAY + timedelta(days=20),
            dif_short_ru="Ташкент-Москва",
            dif_short_uz="Toshkent-Moskva",
        ),
        group=PriorityGroup.DIF,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 2
    assert "💉" in lines[0]
    assert lines[1] == "<b>«Ташкент-Москва»</b>"


def test_idle_negative_appends_short_line() -> None:
    row = _row(
        track_c=OtherTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            closed_at=TODAY - timedelta(days=10),
            description_ru="муж против",
            description_uz="eri qarshi",
        ),
        group=PriorityGroup.IDLE,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 2
    assert "💤" in lines[0]
    assert lines[1] == "<b>«муж против»</b>"


def test_idle_success_no_short_line() -> None:
    row = _row(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            closed_at=TODAY - timedelta(days=5),
        ),
        group=PriorityGroup.IDLE,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "💤" in lines[0]


def test_analysis_active_no_short_line() -> None:
    row = _row(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=TODAY + timedelta(days=5),
        ),
        group=PriorityGroup.ANALYSES,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 1
    assert "🧪" in lines[0]


def test_donor_verdict_appends_short_line() -> None:
    row = _row(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.WAITING_DONOR_VERDICT,
            substage="donor_2nd_waiting",
            donor_verdict_at=TODAY + timedelta(days=15),
            donor_short_ru="донор ок",
            donor_short_uz="donor ok",
        ),
        group=PriorityGroup.WAITING_DONOR_VERDICT,
    )
    lines = format_candidate_state_lines(row, today=TODAY)
    assert len(lines) == 2
    assert "🥼🥼" in lines[0]
    assert lines[1] == "<b>«донор ок»</b>"


def test_uz_short_line() -> None:
    token = _lang_var.set("uz")
    try:
        row = _row(
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=TODAY + timedelta(days=10),
                description_ru="ГВ",
                description_uz="GV",
            ),
            mode=CardMode.OTHER_ACTIVE,
            group=PriorityGroup.OTHER,
        )
        lines = format_candidate_state_lines(row, today=TODAY)
        assert lines[1] == "<b>«GV»</b>"
    finally:
        _lang_var.reset(token)
