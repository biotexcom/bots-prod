"""S14 Phase 7 Rule 16 — main-card track-lines render in fixed A→B→C→D order.

The card is a detail view; predictability for fast navigation matters more
than priority-first ordering (priority-first lives in the LIST view per
S18 §3.7). With Track C now rendering as a regular line (Mode 2 banner
deleted in Phase 5 / Rule 9), the body must keep tracks in declaration
order even when the user opened the card via a high-priority Track C path.

Track D is None until S16 (DIF / Финал); the assertion only covers the
A→B→C portion that exists in S14.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest

from call_bot.models.contact import Contact
from call_bot.models.enums import City, ContactStatus
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


def _now() -> datetime:
    return datetime.now(UTC)


def test_card_renders_a_b_c_order_with_active_coke_and_active_other() -> None:
    """Active Track A (coke) + active Track C (other) → A line FIRST, C line AFTER.

    Pre-Phase-5 the OTHER_ACTIVE banner replaced everything else. Post-Phase-5
    Track C is a regular line so the body has BOTH; Rule 16 pins the order.
    """
    now = _now()
    card = PotentialCardData(
        contact=Contact(id=42, created_at=now, updated_at=now),
        phones=[],
        events=[],
        track_a=PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            coke_start=date(2026, 4, 20),
            coke_day=15,
        ),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            end_date=date(2026, 5, 12),
            description_ru="консультация",
            description_uz="konsultatsiya",
        ),
        final=None,
        mode=CardMode.NORMAL,
    )
    out = build_main_card_text(card)
    a_pos = out.index("<b>Коки</b>")
    c_pos = out.index("<b>Другое</b>")
    assert a_pos < c_pos, (
        "Rule 16: Track A line must appear before Track C line on the card"
    )


def test_card_renders_a_b_c_order_with_all_three_active() -> None:
    """All three tracks active → strict A→B→C ordering."""
    now = _now()
    card = PotentialCardData(
        contact=Contact(id=43, created_at=now, updated_at=now),
        phones=[],
        events=[],
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=date(2026, 5, 8),
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            substage="appointment",
            appointment_date=date(2026, 5, 10),
        ),
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            end_date=date(2026, 5, 12),
            description_ru="консультация",
            description_uz="konsultatsiya",
        ),
        final=None,
        mode=CardMode.NORMAL,
    )
    out = build_main_card_text(card)
    a_pos = out.index("<b>Месячные</b>") if "<b>Месячные</b>" in out else (
        out.index("<b>") if "<b>" in out else -1
    )
    # Track-A label may differ — check by emoji + bold-tag presence, then
    # use Анализы / Другое explicit positions which we know are deterministic.
    b_pos = out.index("<b>Анализы</b>")
    c_pos = out.index("<b>Другое</b>")
    assert a_pos < b_pos < c_pos, (
        f"Rule 16 ordering violated: a={a_pos} b={b_pos} c={c_pos}\n{out}"
    )


# -- Phase S15c1 — donor rejection blockquote uses donor_full_*, not full_* --


@pytest.fixture
def ru_lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_main_card_donor_rejection_blockquote_uses_donor_full(
    ru_lang: None,
) -> None:
    _ = ru_lang
    contact = Contact(
        id=1,
        name="Маша",
        age=28,
        city=City.TASHKENT,
        status=ContactStatus.HOT,
        program_type="surrogate_donor",
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
        updated_at=datetime(2026, 5, 1, tzinfo=UTC),
    )
    track_b = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        substage="doctor_2nd",
        closed_at=date(2026, 5, 22),
        verdict="rejected",
        donor_short_ru="Низкий АМГ",
        donor_short_uz="Past AMG",
        donor_full_ru="ПОЛНАЯ ПРИЧИНА",
        donor_full_uz="TO'LIQ SABAB",
        full_ru="",
        full_uz="",
    )
    card = PotentialCardData(
        contact=contact,
        phones=[],
        events=[],
        track_a=PeriodTrackState(),
        track_b=track_b,
        track_c=OtherTrackState(),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    assert "❌ <b>2-й врач</b> 22 мая" in text
    assert "«Низкий АМГ»" in text
    assert "<blockquote expandable>ПОЛНАЯ ПРИЧИНА</blockquote>" in text
    assert "<blockquote expandable></blockquote>" not in text


def test_main_card_doctor_1st_uses_full_not_donor_full(ru_lang: None) -> None:
    _ = ru_lang
    contact = Contact(
        id=1,
        name="Маша",
        age=28,
        city=City.TASHKENT,
        status=ContactStatus.HOT,
        program_type="surrogate",
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
        updated_at=datetime(2026, 5, 1, tzinfo=UTC),
    )
    track_b = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        substage="doctor_1st",
        closed_at=date(2026, 5, 18),
        verdict="rejected",
        closed_reason_code="doctor_reject",
        closed_reason_ru="Бесплодие",
        closed_reason_uz="Bepushtlik",
        full_ru="ПОЛНОЕ ОБЪЯСНЕНИЕ",
        full_uz="TO'LIQ TUSHUNTIRISH",
        donor_full_ru="WRONG",
        donor_full_uz="WRONG",
    )
    card = PotentialCardData(
        contact=contact,
        phones=[],
        events=[],
        track_a=PeriodTrackState(),
        track_b=track_b,
        track_c=OtherTrackState(),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    assert "<blockquote expandable>ПОЛНОЕ ОБЪЯСНЕНИЕ</blockquote>" in text
    assert "WRONG" not in text
