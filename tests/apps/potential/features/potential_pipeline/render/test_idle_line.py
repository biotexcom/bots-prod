"""Tests for idle_line Track A rendering (S28 Bug #11)."""

from __future__ import annotations

import dataclasses
from collections.abc import Generator
from datetime import date, datetime

import pytest

from apps.potential.features.potential_pipeline.render.idle_line import build_idle_line
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
    ReasonCode,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.services.track_state.question_state import (
    QuestionPerformer,
    QuestionState,
    QuestionStateKind,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_row(period: PeriodState, coke: CokeState | None = None) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="Зулфия",
        pipeline_added_at=datetime(2026, 5, 1),
        period=period,
        coke=coke or CokeState(),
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
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 10)),
            coke=CokeState(
                kind=CokeKind.STOPPED,
                closed_at=date(2026, 5, 10),
                closed_reason_code=ReasonCode.STOPPED_COKE.value,
                closed_reason_ru="побочки, тошнота",
                closed_reason_uz="yon ta'sirlar",
                coke_total_days=7,
            ),
        )
        line, short_text = build_idle_line(row, TODAY)
        assert "💊" in line
        assert "побочки" in short_text

    def test_stopped_coke_shows_counter(self) -> None:
        """S28 Bug #11: Track A coke idle line must show actual/total counter."""
        row = _mk_row(
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 10)),
            coke=CokeState(
                kind=CokeKind.STOPPED,
                closed_at=date(2026, 5, 10),
                closed_reason_code=ReasonCode.STOPPED_COKE.value,
                coke_total_days=7,
            ),
        )
        line, _ = build_idle_line(row, TODAY)
        assert "7/21" in line

    def test_stopped_coke_counter_with_extension(self) -> None:
        """S28 Bug #11: counter denominator uses extension_count."""
        row = _mk_row(
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 10)),
            coke=CokeState(
                kind=CokeKind.STOPPED,
                closed_at=date(2026, 5, 10),
                closed_reason_code=ReasonCode.STOPPED_COKE.value,
                coke_total_days=27,
                extension_count=1,
            ),
        )
        line, _ = build_idle_line(row, TODAY)
        assert "27/42" in line

    def test_idle_dif_stopped_coke_is_success(self) -> None:
        row = _mk_row(
            PeriodState(),
            coke=CokeState(
                kind=CokeKind.STOPPED,
                coke_start=date(2026, 5, 1),
                closed_at=date(2026, 5, 10),
                coke_total_days=10,
                closed_event_id=2,
                closed_auto_trigger="dif_injected",
            ),
        )
        line, full = build_idle_line(row, TODAY)
        assert line.startswith("💤 ✅ 💊")
        # F2-42: this surface renders POST-conversion, so the bold label
        # arrives as HTML — proof the `**` survives md_to_telegram_html.
        assert "<b>Причина закрытия:</b> был укол ДИФ" in full

    def test_idle_manual_stopped_coke_is_negative(self) -> None:
        row = _mk_row(
            PeriodState(),
            coke=CokeState(
                kind=CokeKind.STOPPED,
                coke_start=date(2026, 5, 1),
                closed_at=date(2026, 5, 10),
                coke_total_days=10,
                closed_event_id=2,
                closed_auto_trigger=None,
                full_ru="Перестала",
                full_uz="Toxtatdi",
            ),
        )
        line, _ = build_idle_line(row, TODAY)
        assert line.startswith("💤 ❌ 💊")

    def test_idle_legacy_flight_stopped_coke_is_negative(self) -> None:
        # Legacy prod events carry auto_trigger="flown"; only "dif_injected" is a
        # success-stop. A "flown" stop must classify ❌ CLOSED_NEGATIVE, not ✅.
        row = _mk_row(
            PeriodState(),
            coke=CokeState(
                kind=CokeKind.STOPPED,
                coke_start=date(2026, 5, 1),
                closed_at=date(2026, 5, 10),
                coke_total_days=10,
                closed_event_id=2,
                closed_auto_trigger="flown",
                full_ru="Улетела",
                full_uz="Uchib ketdi",
            ),
        )
        line, _ = build_idle_line(row, TODAY)
        assert line.startswith("💤 ❌ 💊")

    def test_period_cancelled_shows_short_text(self) -> None:
        """S28 Bug #11: period cancelled idle line shows short reason text."""
        row = _mk_row(
            PeriodState(
                kind=PeriodKind.CANCELLED,
                closed_at=date(2026, 5, 10),
                closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
                closed_reason_ru="не отвечала",
                closed_reason_uz="javob bermadi",
            )
        )
        line, short_text = build_idle_line(row, TODAY)
        assert "🌙" in line
        assert "не отвечала" in short_text


class TestIdleLineExpandable:
    def test_positive_close_shows_expandable(self) -> None:
        """S51 Bug 3: expandable shown for positive closes with full_ru text."""
        row = _mk_row(
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 10)),
            coke=CokeState(
                kind=CokeKind.FINISHED,
                closed_at=date(2026, 5, 10),
                closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
                closed_reason_ru="Экзамены.",
                coke_total_days=21,
            ),
        )
        _, full_text = build_idle_line(row, TODAY)
        assert "Экзамены" in full_text

    def test_positive_close_empty_full_text_no_expandable(self) -> None:
        """Positive close with empty full_ru/uz → no expandable."""
        row = _mk_row(
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 10)),
            coke=CokeState(
                kind=CokeKind.FINISHED,
                closed_at=date(2026, 5, 10),
                closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
                coke_total_days=21,
            ),
        )
        _, full_text = build_idle_line(row, TODAY)
        assert full_text == ""


class TestIdleLineQuestion:
    """f9 §4.10: a CLOSED doctor question joins the 💤 candidates."""

    def _row_with_question(self, q: QuestionState) -> CandidateRow:
        row = _mk_row(
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 1))
        )
        return dataclasses.replace(row, question=q)

    def test_a_denied_ruling_newer_than_everything_wins_the_idle_line(self) -> None:
        row = self._row_with_question(
            QuestionState(
                kind=QuestionStateKind.DENIED,
                ask_event_id=10,
                close_date=date(2026, 5, 12),
                question_ru="можно ли её?",
                answer_ru="нельзя — гипертония",
                clinician_kind="doctor",
            )
        )
        line, full = build_idle_line(row, TODAY)
        # The existing doctor-icon rule renders a deny 🔴 (not ❌) — no new rules.
        assert "🥼" in line
        assert "🔴" in line
        assert "нельзя — гипертония" in full

    def test_an_allowed_ruling_renders_the_success_marker(self) -> None:
        row = self._row_with_question(
            QuestionState(
                kind=QuestionStateKind.ALLOWED,
                ask_event_id=10,
                close_date=date(2026, 5, 12),
                question_ru="можно ли её?",
                answer_ru="можно, с марта",
                clinician_kind="chief_doctor",
            )
        )
        line, full = build_idle_line(row, TODAY)
        assert "🥼" in line
        assert "можно, с марта" in full

    def test_a_closed_lab_question_wears_the_lab_icon(self) -> None:
        """Post-work (reviewer fan-out): the idle candidate hardcoded the
        doctor icon from the pre-T12 world where every closed question WAS a
        doctor question. A closed lab question must wear the lab's own icon,
        mirroring question_line.py's performer rule."""
        row = self._row_with_question(
            QuestionState(
                kind=QuestionStateKind.ALLOWED,
                ask_event_id=10,
                close_date=date(2026, 5, 12),
                question_ru="какая пробирка нужна?",
                answer_ru="фиолетовая, ЭДТА",
                performer=QuestionPerformer.LAB,
            )
        )
        line, full = build_idle_line(row, TODAY)
        assert "🧪" in line
        assert "🥼" not in line
        assert "фиолетовая, ЭДТА" in full

    def test_an_open_question_never_reaches_the_idle_line(self) -> None:
        # An OPEN question shows as its own list line, not as a 💤 winner.
        row = self._row_with_question(
            QuestionState(
                kind=QuestionStateKind.OPEN,
                ask_event_id=10,
                ask_date=date(2026, 5, 13),
                question_ru="можно ли её?",
            )
        )
        line, _full = build_idle_line(row, TODAY)
        assert "🥼" not in line
