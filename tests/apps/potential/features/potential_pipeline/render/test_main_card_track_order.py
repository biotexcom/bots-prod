"""S32 — main-card track-lines: 🔖 Другое first, then A→B→D."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest

from apps.call_bot.models.contact import Contact
from apps.call_bot.models.enums import City, ContactStatus
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_text,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from libs.core.i18n import _lang_var


def _now() -> datetime:
    return datetime.now(UTC)


def test_card_renders_chronological_order_coke_before_other() -> None:
    now = _now()
    card = PotentialCardData(
        contact=Contact(id=42, created_at=now, updated_at=now),
        phones=[],
        events=[],
        period=PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 10)),
        coke=CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 11), coke_day=15),
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            end_date=date(2026, 5, 12),
        ),
        final=None,
        mode=CardMode.NORMAL,
    )
    out = build_main_card_text(card)
    bookmark_pos = out.index("🔖")
    moon_pos = out.index("🌙")
    pill_pos = out.index("💊")
    assert bookmark_pos < moon_pos < pill_pos


def test_card_renders_pipeline_order_a_before_b_before_c() -> None:
    """S25 Feature 10: fixed pipeline order A→B→C regardless of dates."""
    now = _now()
    card = PotentialCardData(
        contact=Contact(id=43, created_at=now, updated_at=now),
        phones=[],
        events=[],
        period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20)),
        coke=CokeState(),
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 5, 10),
        ),
        track_c=OtherTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            closed_at=date(2026, 4, 5),
        ),
        final=None,
        mode=CardMode.NORMAL,
    )
    out = build_main_card_text(card)
    bookmark_pos = out.index("🔖")
    moon_pos = out.index("🌙")
    test_tube_pos = out.index("🧪")
    assert bookmark_pos < moon_pos < test_tube_pos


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
    card = PotentialCardData(
        contact=contact,
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        analyses=AnalysesState(
            kind=TrackBStageKind.CLOSED_SUCCESS, closed_at=date(2026, 5, 10)
        ),
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_SUCCESS,
            closed_at=date(2026, 5, 18),
            verdict="ok",
        ),
        doctor_2nd=Doctor2ndState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 5, 22),
            verdict="rejected",
            donor_verdict_at=date(2026, 5, 18),
            donor_full_ru="ПОЛНАЯ ПРИЧИНА",
            donor_full_uz="TO'LIQ SABAB",
        ),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    assert "🔴 🥼🥼" in text
    # Change 16 item 6: the rejection accordion opens with its bold label.
    # Owner 2026-08-18: the bold label rides the collapsed line; the
    # expandable keeps only the doctor's own reason.
    assert "🔴 🥼🥼 <b>Не подходит</b>" in text
    assert "<blockquote expandable>ПОЛНАЯ ПРИЧИНА</blockquote>" in text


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
    card = PotentialCardData(
        contact=contact,
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        analyses=AnalysesState(
            kind=TrackBStageKind.CLOSED_SUCCESS, closed_at=date(2026, 5, 10)
        ),
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 5, 18),
            verdict="rejected",
            full_ru="ПОЛНОЕ ОБЪЯСНЕНИЕ",
            full_uz="TO'LIQ TUSHUNTIRISH",
        ),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    # Owner 2026-08-18: the bold label rides the collapsed line; the
    # expandable keeps only the doctor's own reason.
    assert "<b>Не подходит</b>" in text
    assert "<blockquote expandable>ПОЛНОЕ ОБЪЯСНЕНИЕ</blockquote>" in text
    assert "WRONG" not in text
