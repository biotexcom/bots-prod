"""S54 — idle line bugfixes: STARTED period, split coke/period, expandable fallback, tiebreak."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.idle_line import build_idle_line
from potential.models.enums import CardMode, PriorityGroup, TrackBStageKind, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)

TODAY = date(2026, 5, 27)
_TS = datetime(2026, 4, 1)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_row(
    *,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="Тест",
        pipeline_added_at=_TS,
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_b=track_b or AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.IDLE,
        sort_key=(5, 0, 0.0, 1),
    )


class TestBugfix1PeriodStarted:
    def test_started_period_shows_moon_success(self) -> None:
        row = _mk_row(
            period=PeriodState(
                kind=PeriodKind.STARTED,
                period_date=date(2026, 5, 20),
                full_ru="переносила 3 дня",
            ),
        )
        line, full = build_idle_line(row, TODAY)
        assert "✅" in line
        assert "🌙" in line
        assert "переносила" in full

    def test_cancelled_period_shows_moon_negative(self) -> None:
        row = _mk_row(
            period=PeriodState(
                kind=PeriodKind.CANCELLED,
                closed_at=date(2026, 5, 18),
                closed_reason_ru="не отвечала",
                full_ru="причина отмены",
            ),
        )
        line, full = build_idle_line(row, TODAY)
        assert "❌" in line
        assert "🌙" in line

    def test_coke_finished_independent_of_period(self) -> None:
        row = _mk_row(
            period=PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 15)),
            coke=CokeState(
                kind=CokeKind.FINISHED,
                closed_at=date(2026, 5, 20),
                coke_total_days=21,
            ),
        )
        line, _ = build_idle_line(row, TODAY)
        assert "💊" in line
        assert "✅" in line

    def test_coke_stopped_independent_of_period(self) -> None:
        row = _mk_row(
            period=PeriodState(kind=PeriodKind.EMPTY),
            coke=CokeState(
                kind=CokeKind.STOPPED,
                closed_at=date(2026, 5, 19),
                coke_total_days=14,
                closed_reason_ru="побочки",
            ),
        )
        line, _ = build_idle_line(row, TODAY)
        assert "💊" in line
        assert "❌" in line


class TestBugfix6DonorVerdictIdle:
    def test_donor_rejected_shows_rejection_text(self) -> None:
        row = _mk_row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_SUCCESS,
                substage="doctor_2nd",
                closed_at=date(2026, 5, 20),
                donor_full_ru="не прошла тесты",
                donor_full_uz="testlardan o'tmadi",
                doctor_2nd_kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_event_id=10,
            ),
        )
        _, full = build_idle_line(row, TODAY)
        assert "не прошла тесты" in full

    def test_donor_rejected_shows_red_circle(self) -> None:
        row = _mk_row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_SUCCESS,
                substage="doctor_2nd",
                closed_at=date(2026, 5, 20),
                doctor_2nd_kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_event_id=10,
            ),
        )
        line, _ = build_idle_line(row, TODAY)
        assert "🔴" in line
        assert "✅" not in line

    def test_donor_approved_shows_checkmark(self) -> None:
        row = _mk_row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_SUCCESS,
                substage="doctor_2nd",
                closed_at=date(2026, 5, 20),
                doctor_2nd_kind=TrackBStageKind.CLOSED_SUCCESS,
                closed_event_id=10,
            ),
        )
        line, _ = build_idle_line(row, TODAY)
        assert "✅" in line

    def test_period_started_expandable_uses_full_ru(self) -> None:
        row = _mk_row(
            period=PeriodState(
                kind=PeriodKind.STARTED,
                period_date=date(2026, 5, 20),
                full_ru="пришли на 3-й день",
                closed_event_id=5,
            ),
        )
        _, full = build_idle_line(row, TODAY)
        assert "пришли на 3-й день" in full

    def test_coke_finished_expandable_uses_full_ru(self) -> None:
        row = _mk_row(
            coke=CokeState(
                kind=CokeKind.FINISHED,
                closed_at=date(2026, 5, 20),
                coke_total_days=21,
                full_ru="продлевали +7",
                closed_event_id=5,
            ),
        )
        _, full = build_idle_line(row, TODAY)
        assert "продлевали +7" in full
