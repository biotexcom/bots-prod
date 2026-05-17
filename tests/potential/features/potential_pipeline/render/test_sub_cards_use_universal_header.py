"""S14 Phase 8 Task 8.1 — every sub-card text starts with `build_subcard_header`.

Rule 14: sub-cards (sub_period, sub_coke, sub_treatment, sub_other,
sub_analyses_waiting, sub_analyses_result, sub_finale) MUST emit the
universal slim header (bold-name + age/city + optional program-line)
followed by a blank separator and the sub-card-specific body.

This test locks the migration: each sub-card text MUST start with
`<b>👩 {name}</b>` and the second line MUST be the age/city line. The
program line is empty until S15 wires `program_type`, so we assert the
2-line form only.

Track-line / blockquote bodies and per-sub-card content are out of scope
(covered by per-sub-card render tests).
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from call_bot.models.enums import City
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.sub_analyses_result import (
    build_sub_analyses_result_text,
)
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    build_sub_analyses_waiting_text,
)
from potential.features.potential_pipeline.render.sub_coke import build_sub_coke_text
from potential.features.potential_pipeline.render.sub_finale import (
    build_sub_finale_text,
)
from potential.features.potential_pipeline.render.sub_other import build_sub_other_text
from potential.features.potential_pipeline.render.sub_period import (
    build_sub_period_text,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    build_sub_treatment_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_card(
    *,
    name: str = "Маша",
    age: int = 28,
    city: City | None = City.TASHKENT,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name=name,
            age=age,
            city=city,
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_b=track_b or AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def _assert_starts_with_universal_header(text: str, *, name: str = "Маша") -> None:
    """Header must be `<b>👩 {name}</b>\\n{age} лет  📍 {city}\\n\\n{body}`."""
    lines = text.split("\n")
    assert len(lines) >= 3, f"Expected at least 3 lines, got {len(lines)}: {text!r}"
    assert lines[0] == f"<b>👩 {name}</b>", (
        f"Sub-card must start with bold-name header (Rule 14); got {lines[0]!r}"
    )
    assert "лет" in lines[1] and "📍" in lines[1], (
        f"Second line must be age/city line; got {lines[1]!r}"
    )
    assert lines[2] == "", (
        f"Third line must be blank separator (program-line skipped when None); "
        f"got {lines[2]!r}"
    )


def test_sub_period_starts_with_universal_header() -> None:
    card = _mk_card(
        period=PeriodState(
            kind=PeriodKind.WAITING, expected=date(2026, 5, 10), waiting_event_id=1
        ),
        coke=CokeState(),
    )
    text = build_sub_period_text(
        card=card,
        state=card.period,
        now=date(2026, 5, 5),
    )
    _assert_starts_with_universal_header(text)


def test_sub_coke_starts_with_universal_header() -> None:
    card = _mk_card(
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=CokeState(
            kind=CokeKind.ACTIVE,
            coke_start=date(2026, 5, 1),
            coke_day=5,
            coke_event_id=2,
        ),
    )
    text = build_sub_coke_text(
        card=card,
        state=card.coke,
        now=date(2026, 5, 5),
    )
    _assert_starts_with_universal_header(text)


def test_sub_treatment_starts_with_universal_header() -> None:
    card = _mk_card(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_end_date=date(2026, 5, 20),
            short_ru="Лечение",
            short_uz="Davolanish",
            full_ru="Назначен курс лечения",
            full_uz="Davolash kursi",
        ),
    )
    text = build_sub_treatment_text(
        card=card,
        state=card.track_b,
        now=date(2026, 5, 5),
    )
    _assert_starts_with_universal_header(text)


def test_sub_other_starts_with_universal_header() -> None:
    card = _mk_card(
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            end_date=date(2026, 5, 20),
            description_ru="Ждёт встречу",
            description_uz="Uchrashuv kutmoqda",
        ),
    )
    text = build_sub_other_text(
        card=card,
        state=card.track_c,
        now=date(2026, 5, 5),
    )
    _assert_starts_with_universal_header(text)


def test_sub_analyses_waiting_starts_with_universal_header() -> None:
    card = _mk_card(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=date(2026, 5, 10),
            appointment_event_id=7,
        ),
    )
    text = build_sub_analyses_waiting_text(
        card=card,
        state=card.track_b,
        now=date(2026, 5, 5),
    )
    _assert_starts_with_universal_header(text)


def test_sub_analyses_result_starts_with_universal_header() -> None:
    card = _mk_card(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=date(2026, 5, 1),
            appointment_event_id=7,
            submitted_at=date(2026, 5, 1),
            submitted_event_id=8,
        ),
    )
    text = build_sub_analyses_result_text(
        card=card,
        state=card.track_b,
        now=date(2026, 5, 5),
    )
    _assert_starts_with_universal_header(text)


def test_sub_finale_starts_with_universal_header() -> None:
    card = _mk_card()
    text = build_sub_finale_text(card)
    _assert_starts_with_universal_header(text)


class TestSubcardHeaderBoldProgram:
    def test_program_line_is_bold(self) -> None:
        from potential.features.potential_pipeline.render.header import (
            build_subcard_header,
        )

        card = _mk_card()
        header = build_subcard_header(card, program_type="surrogate")
        lines = header.split("\n")
        prog_line = next(line for line in lines if "Сурмама" in line)
        assert "<b>Сурмама</b>" in prog_line

    def test_program_line_preceded_by_blank_line(self) -> None:
        from potential.features.potential_pipeline.render.header import (
            build_subcard_header,
        )

        card = _mk_card()
        header = build_subcard_header(card, program_type="surrogate")
        lines = header.split("\n")
        prog_idx = next(i for i, line in enumerate(lines) if "Сурмама" in line)
        assert prog_idx >= 2
        assert lines[prog_idx - 1] == ""
