"""Phase S14 §1.5 — sub-card render output MUST NOT contain hint lines.

The relative+absolute date in the new Y-format track-line carries the urgency
that hints used to convey, so the dynamic hint table is removed from every
sub-card. This test asserts the absence of every hint icon (`💡` / `⏰`) and
the Russian/Uzbek hint phrases ("Осталось …", "Срок прошёл …", "kun qoldi",
"День N из 21", "Курс закончился", "Обычный срок", "без результата",
"Сегодня последний день") in the output of every sub-card render.

`⏳` is NOT a hint icon — it appears in the section header "Ждём месячные до
DD.MM.YYYY" / "Oylik kutilmoqda DD.MM.YYYY gacha" and stays. `⚠️` and `🔴`
appear in LLM error banners (S13 §D) and remain valid for that surface.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.sub_analyses_result import (
    build_sub_analyses_result_text,
)
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    build_sub_analyses_waiting_text,
)
from potential.features.potential_pipeline.render.sub_coke import (
    build_sub_coke_text,
)
from potential.features.potential_pipeline.render.sub_other import (
    build_sub_other_text,
)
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
    OtherTrackState,
    PeriodTrackState,
)

# Hint phrases that the dynamic hint tables produce. Drawn from
# WAITING_HINTS_*, COKE_HINTS_*, ANALYSES_*_HINTS_*, TREATMENT_HINTS_*,
# and SubOtherTemplates.hint_*. Banners and headers have been verified to
# never use these phrases (`⏳` is the header icon for "Ждём месячные …").
_HINT_MARKERS: tuple[str, ...] = (
    # Generic hint icons — only used in hint lines (verified by grep).
    "💡",
    "⏰",
    # Russian phrases distinctive to hint tables.
    "Осталось",
    "Прошло",
    "Срок прошёл",
    "Курс закончился",
    "Обычный срок",
    "без результата",
    "Сегодня последний день",
    "Сегодня ожидаем",
    "Сегодня день сдачи",
    "Сегодня срок",
    "Завтра день сдачи",
    "Лечение закончилось",
    "Задерживается",
    "Задержка",
    "День ",  # "💡 День N из 21" (coke active)
    "Уже можно узнать",
    # Uzbek phrases distinctive to hint tables.
    "kun qoldi",
    "kun oldin",
    "Bugun",
    "Topshirishga",
    "Ertaga",
    "Odatdagi muddat",
    "Kurs tugagan",
    "natija yo'q",
    "shoshilinch",
    "Davolanish ",
    "Muddat ",
)


def _assert_no_hint_markers(text: str) -> None:
    for marker in _HINT_MARKERS:
        assert marker not in text, (
            f"sub-card output still contains hint marker {marker!r}: {text!r}"
        )


@pytest.fixture
def ru() -> Iterator[None]:
    t = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(t)


@pytest.fixture
def uz() -> Iterator[None]:
    t = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(t)


def _card(
    *,
    track_a: PeriodTrackState | None = None,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=42,
            name="Маша Иванова",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        track_a=track_a or PeriodTrackState(),
        track_b=track_b or AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


# ---- sub_period ----------------------------------------------------------


def _period_state(*, overdue_days: int = 0) -> PeriodTrackState:
    return PeriodTrackState(
        period_kind=PeriodKind.WAITING,
        expected=date(2026, 4, 25),
        overdue_days=overdue_days,
        waiting_event_id=7,
    )


def test_sub_period_no_hint_in_time_ru(ru: None) -> None:
    _ = ru
    state = _period_state()
    text = build_sub_period_text(
        card=_card(track_a=state),
        state=state,
        now=date(2026, 4, 18),
    )
    _assert_no_hint_markers(text)


def test_sub_period_no_hint_overdue_ru(ru: None) -> None:
    _ = ru
    state = _period_state(overdue_days=5)
    text = build_sub_period_text(
        card=_card(track_a=state),
        state=state,
        now=date(2026, 4, 30),
    )
    _assert_no_hint_markers(text)


def test_sub_period_no_hint_in_time_uz(uz: None) -> None:
    _ = uz
    state = _period_state()
    text = build_sub_period_text(
        card=_card(track_a=state),
        state=state,
        now=date(2026, 4, 18),
    )
    _assert_no_hint_markers(text)


# ---- sub_coke ------------------------------------------------------------


def _coke_state(day: int) -> PeriodTrackState:
    return PeriodTrackState(
        period_kind=PeriodKind.STARTED,
        coke_kind=CokeKind.ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=day,
        coke_event_id=9,
    )


@pytest.mark.parametrize("day", [1, 7, 21, 22])
def test_sub_coke_no_hint_ru(ru: None, day: int) -> None:
    _ = ru
    state = _coke_state(day)
    text = build_sub_coke_text(
        card=_card(track_a=state),
        state=state,
        now=date(2026, 4, 25),
    )
    _assert_no_hint_markers(text)


def test_sub_coke_no_hint_uz(uz: None) -> None:
    _ = uz
    state = _coke_state(7)
    text = build_sub_coke_text(
        card=_card(track_a=state),
        state=state,
        now=date(2026, 5, 1),
    )
    _assert_no_hint_markers(text)


# ---- sub_treatment -------------------------------------------------------


def _treatment_state() -> AnalysisTrackState:
    return AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
        treatment_event_id=10,
        treatment_description_ru="бесплодие, 2 недели антибиотиков",
        treatment_description_uz="bepushtlik, 2 hafta antibiotik",
    )


def test_sub_treatment_no_hint_in_time_ru(ru: None) -> None:
    _ = ru
    state = _treatment_state()
    text = build_sub_treatment_text(
        card=_card(track_b=state),
        state=state,
        now=date(2026, 4, 25),
    )
    _assert_no_hint_markers(text)


def test_sub_treatment_no_hint_overdue_ru(ru: None) -> None:
    _ = ru
    state = _treatment_state()
    text = build_sub_treatment_text(
        card=_card(track_b=state),
        state=state,
        now=date(2026, 5, 12),  # 10 days past end_date
    )
    _assert_no_hint_markers(text)


def test_sub_treatment_no_hint_in_time_uz(uz: None) -> None:
    _ = uz
    state = _treatment_state()
    text = build_sub_treatment_text(
        card=_card(track_b=state),
        state=state,
        now=date(2026, 4, 25),
    )
    _assert_no_hint_markers(text)


# ---- sub_analyses_waiting ------------------------------------------------


def _waiting_state() -> AnalysisTrackState:
    return AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 4, 22),
        appointment_event_id=7,
        is_retake=False,
    )


def test_sub_analyses_waiting_no_hint_in_time_ru(ru: None) -> None:
    _ = ru
    state = _waiting_state()
    text = build_sub_analyses_waiting_text(
        card=_card(track_b=state),
        state=state,
        now=date(2026, 4, 19),
    )
    _assert_no_hint_markers(text)


def test_sub_analyses_waiting_no_hint_overdue_ru(ru: None) -> None:
    _ = ru
    state = _waiting_state()
    text = build_sub_analyses_waiting_text(
        card=_card(track_b=state),
        state=state,
        now=date(2026, 4, 25),
    )
    _assert_no_hint_markers(text)


def test_sub_analyses_waiting_no_hint_uz(uz: None) -> None:
    _ = uz
    state = _waiting_state()
    text = build_sub_analyses_waiting_text(
        card=_card(track_b=state),
        state=state,
        now=date(2026, 4, 19),
    )
    _assert_no_hint_markers(text)


# ---- sub_analyses_result -------------------------------------------------


def _result_state() -> AnalysisTrackState:
    return AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        submitted_at=date(2026, 4, 18),
        submitted_event_id=8,
    )


@pytest.mark.parametrize("days_offset", [1, 5, 8])
def test_sub_analyses_result_no_hint_ru(ru: None, days_offset: int) -> None:
    _ = ru
    state = _result_state()
    text = build_sub_analyses_result_text(
        card=_card(track_b=state),
        state=state,
        now=date(2026, 4, 18) + (date(2026, 4, 19) - date(2026, 4, 18)) * days_offset,
    )
    _assert_no_hint_markers(text)


def test_sub_analyses_result_no_hint_uz(uz: None) -> None:
    _ = uz
    state = _result_state()
    text = build_sub_analyses_result_text(
        card=_card(track_b=state),
        state=state,
        now=date(2026, 4, 19),
    )
    _assert_no_hint_markers(text)


# ---- sub_other -----------------------------------------------------------


def _other_state(*, end_date: date) -> OtherTrackState:
    return OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        description_ru="Кредит закрыть",
        description_uz="Kredit yopish",
        end_date=end_date,
        other_event_id=99,
    )


@pytest.mark.parametrize(
    "end_date",
    [
        date(2026, 4, 30),  # 10 days remaining
        date(2026, 4, 21),  # 1 day remaining
        date(2026, 4, 20),  # today
        date(2026, 4, 17),  # 3 days overdue
        date(2026, 4, 9),  # 11 days overdue
    ],
)
def test_sub_other_no_hint_ru(ru: None, end_date: date) -> None:
    _ = ru
    state = _other_state(end_date=end_date)
    text = build_sub_other_text(
        card=_card(track_c=state),
        state=state,
        now=date(2026, 4, 20),
    )
    _assert_no_hint_markers(text)


def test_sub_other_no_hint_uz(uz: None) -> None:
    _ = uz
    state = _other_state(end_date=date(2026, 4, 30))
    text = build_sub_other_text(
        card=_card(track_c=state),
        state=state,
        now=date(2026, 4, 20),
    )
    _assert_no_hint_markers(text)
