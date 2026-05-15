"""Phase S14 E2E scenario — full main-card overhaul verification.

Validates the core S14 rendering changes:
- No mode banners (Mode 2/3/4/5 banners deleted)
- Track-lines render in A→B→C→D order
- Track B button label reflects substage (🥼 1-й врач after submission)
- [📜 История] button does NOT appear
- Doctor-rejected card has track-action buttons styled danger
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
    build_main_card_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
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


def _contact() -> Contact:
    return Contact(
        id=1,
        name="Тест",
        created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
    )


class TestNoBanners:
    """S14 Phase 5 — mode banners deleted."""

    def test_no_mode_banner_text_in_normal_card(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(
                kind=TrackStateKind.WAITING_PERIOD,
                expected=date(2027, 5, 10),
            ),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                appointment_date=date(2027, 5, 15),
            ),
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=date(2027, 5, 20),
                description_ru="Диета",
                description_uz="Dieta",
            ),
            final=None,
            mode=CardMode.NORMAL,
        )
        text = build_main_card_text(card)
        assert "⚠️" not in text
        assert "В программе" not in text
        assert "Не попала" not in text


class TestTrackOrder:
    """S14 Rule 16 — A→B→C→D order in the body."""

    def test_track_a_before_track_b_before_track_c(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(
                kind=TrackStateKind.WAITING_PERIOD,
                expected=date(2026, 5, 10),
            ),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                appointment_date=date(2026, 5, 15),
                substage="appointment",
            ),
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=date(2026, 5, 20),
                description_ru="Диета",
                description_uz="Dieta",
            ),
            final=None,
            mode=CardMode.NORMAL,
        )
        text = build_main_card_text(card)
        lines = text.splitlines()
        a_idx = next((i for i, ln in enumerate(lines) if "🌙" in ln), -1)
        b_idx = next((i for i, ln in enumerate(lines) if "🧪" in ln), -1)
        c_idx = next((i for i, ln in enumerate(lines) if "🔖" in ln), -1)
        assert a_idx != -1 and b_idx != -1 and c_idx != -1, (
            f"Missing tracks in text: A={a_idx}, B={b_idx}, C={c_idx}"
        )
        assert a_idx < b_idx < c_idx, f"Order violated: A={a_idx}, B={b_idx}, C={c_idx}"


class TestTrackBButton:
    """S14 Rule 10 — dynamic Track B button label per substage."""

    def test_doctor_1st_waiting_shows_doctor_label(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                substage="doctor_1st_waiting",
                submitted_at=date(2026, 4, 20),
            ),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        kb = build_main_card_keyboard(card)
        all_texts = [btn.text for row in kb.inline_keyboard for btn in row]
        assert any("врач" in t for t in all_texts), f"No '1-й врач' button: {all_texts}"

    def test_treatment_substage_shows_treatment_label(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                substage="treatment",
                treatment_end_date=date(2026, 5, 30),
            ),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        kb = build_main_card_keyboard(card)
        all_texts = [btn.text for row in kb.inline_keyboard for btn in row]
        assert any("Лечение" in t for t in all_texts), (
            f"No 'Лечение' button: {all_texts}"
        )


class TestNoHistoryButton:
    """S14 Phase 5 — [📜 История] button removed."""

    def test_no_history_button_in_keyboard(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        kb = build_main_card_keyboard(card)
        all_texts = [btn.text for row in kb.inline_keyboard for btn in row]
        assert not any("История" in t for t in all_texts), (
            f"History button found: {all_texts}"
        )


class TestWaitingCokeButtonStyle:
    """Bug 4: WAITING_COKE + OTHER_ACTIVE → danger, not primary."""

    def test_waiting_coke_with_other_active_uses_danger_style(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(
                kind=TrackStateKind.WAITING_COKE,
                period_date=date(2026, 5, 10),
            ),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=date(2026, 6, 10),
                description_ru="Диета",
                description_uz="Dieta",
            ),
            final=None,
            mode=CardMode.NORMAL,
        )
        kb = build_main_card_keyboard(card)
        period_btn = kb.inline_keyboard[0][0]
        assert period_btn.style == "danger"

    def test_waiting_coke_without_other_active_uses_primary_style(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(
                kind=TrackStateKind.WAITING_COKE,
                period_date=date(2026, 5, 10),
            ),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        kb = build_main_card_keyboard(card)
        period_btn = kb.inline_keyboard[0][0]
        assert period_btn.style == "primary"


class TestDoctorRejectedDanger:
    """S14 Rule 1 — doctor-rejected card has danger-styled track buttons."""

    def test_rejected_card_buttons_styled_danger(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[],
            events=[],
            track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_NEGATIVE,
                closed_at=date(2026, 4, 25),
                closed_reason_code="rejected",
                substage="doctor_1st",
            ),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        kb = build_main_card_keyboard(card)
        track_buttons = kb.inline_keyboard[0] + kb.inline_keyboard[1]
        for btn in track_buttons:
            assert getattr(btn, "style", None) == "danger", (
                f"Button '{btn.text}' not styled danger: "
                f"style={getattr(btn, 'style', None)}"
            )
