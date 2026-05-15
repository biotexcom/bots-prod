"""Tests for idle_line Track A rendering (S28 Bug #11)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.idle_line import build_idle_line
from potential.models.enums import CardMode, PriorityGroup, ReasonCode, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.period_enums import PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_row(track_a: PeriodTrackState) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="Зулфия",
        pipeline_added_at=datetime(2026, 5, 1),
        track_a=track_a,
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.IDLE,
        sort_key=(5, 0, 0.0, 1),
    )


TODAY = date(2026, 5, 14)


class TestIdleLineTrackA:
    def test_stopped_coke_shows_short_text(self) -> None:
        """S28 Bug #11: Track A idle line must show short reason text."""
        row = _mk_row(
            PeriodTrackState(
                period_kind=PeriodKind.CANCELLED,
                closed_at=date(2026, 5, 10),
                closed_reason_code=ReasonCode.STOPPED_COKE.value,
                closed_reason_ru="побочки, тошнота",
                closed_reason_uz="yon ta'sirlar",
                coke_total_days=7,
            )
        )
        line, short_text = build_idle_line(row, TODAY)
        assert "💊" in line
        assert "побочки" in short_text

    def test_stopped_coke_shows_counter(self) -> None:
        """S28 Bug #11: Track A coke idle line must show actual/total counter."""
        row = _mk_row(
            PeriodTrackState(
                period_kind=PeriodKind.CANCELLED,
                closed_at=date(2026, 5, 10),
                closed_reason_code=ReasonCode.STOPPED_COKE.value,
                coke_total_days=7,
            )
        )
        line, _ = build_idle_line(row, TODAY)
        assert "7/21" in line

    def test_stopped_coke_counter_with_extension(self) -> None:
        """S28 Bug #11: counter denominator uses extension_count."""
        row = _mk_row(
            PeriodTrackState(
                period_kind=PeriodKind.CANCELLED,
                closed_at=date(2026, 5, 10),
                closed_reason_code=ReasonCode.STOPPED_COKE.value,
                coke_total_days=27,
                extension_count=1,
            )
        )
        line, _ = build_idle_line(row, TODAY)
        assert "27/42" in line

    def test_period_cancelled_shows_short_text(self) -> None:
        """S28 Bug #11: period cancelled idle line shows short reason text."""
        row = _mk_row(
            PeriodTrackState(
                period_kind=PeriodKind.CANCELLED,
                closed_at=date(2026, 5, 10),
                closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
                closed_reason_ru="не отвечала",
                closed_reason_uz="javob bermadi",
            )
        )
        line, short_text = build_idle_line(row, TODAY)
        assert "🌙" in line
        assert "не отвечала" in short_text
