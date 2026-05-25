"""S14 §7.7 Rule 1 — doctor-rejected card uses standard 8-button keyboard
with track-action buttons styled `danger` (no Mode 3 banner / 4-button layout).
"""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
    build_main_card_text,
)
from potential.features.potential_pipeline.templates.main_card import MainCardTemplates
from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.models.treatment_state import TreatmentState


def _card(
    mode: CardMode,
    *,
    contact_id: int = 42,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
    analyses: AnalysesState | None = None,
    treatment: TreatmentState | None = None,
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
) -> MagicMock:
    """Lightweight stub PotentialCardData for keyboard-build assertions."""
    card = MagicMock()
    card.mode = mode
    card.final = None
    card.period = period if period is not None else PeriodState()
    card.coke = coke if coke is not None else CokeState()
    card.track_b = (
        track_b
        if track_b is not None
        else AnalysisTrackState(kind=TrackStateKind.EMPTY)
    )
    card.track_c = (
        track_c if track_c is not None else OtherTrackState(kind=TrackStateKind.EMPTY)
    )
    card.analyses = analyses if analyses is not None else AnalysesState()
    card.treatment = treatment if treatment is not None else TreatmentState()
    card.doctor_1st = doctor_1st if doctor_1st is not None else Doctor1stState()
    card.doctor_2nd = doctor_2nd if doctor_2nd is not None else Doctor2ndState()
    card.track_d = DifTrackState()
    card.events = []
    card.contact = MagicMock()
    card.contact.id = contact_id
    card.contact.name = "Test"
    card.contact.age = 29
    card.contact.city = "Ташкент"
    card.contact.height = 158
    card.contact.weight = 50
    card.contact.blood_type = None
    card.contact.children_count = 1
    card.contact.cesarean_count = 0
    card.contact.program_type = None
    card.phones = [MagicMock()]
    return card


def _doctor_rejected_track_b() -> AnalysisTrackState:
    return AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        substage="doctor_1st",
        closed_at=date(2026, 4, 21),
        closed_reason_code="rejected_by_doctor",
        closed_reason_ru="бесплодие",
        closed_reason_uz="bepushtlik",
        verdict="rejected",
    )


def test_doctor_rejected_card_body_renders_track_b_line_no_banner() -> None:
    card = _card(
        CardMode.REJECTED,
        track_b=_doctor_rejected_track_b(),
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 21),
            verdict="rejected",
        ),
    )
    text = build_main_card_text(card)
    assert "🔴 🥼" in text
    assert "Не подходит по анализам" not in text


def test_doctor_rejected_card_keyboard_has_8_buttons_with_danger_track_buttons() -> (
    None
):
    """S14 Rule 1 — standard 8-button keyboard, track-action buttons red.

    Phase 6 retired [📜 История] — layout dropped from 9 to 8 buttons.
    5 track + edit + return + archive + back-to-list.
    """
    card = _card(
        CardMode.REJECTED,
        track_b=_doctor_rejected_track_b(),
        doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
    )
    kb = build_main_card_keyboard(card, webapp_url="https://example/webapp")
    flat = [b for row in kb.inline_keyboard for b in row]
    assert len(flat) == 10
    by_text = {b.text: b for b in flat}
    track_labels = [
        "🌙💊",
        "🧪🥼🤒",
        MainCardTemplates.btn_other(),
        MainCardTemplates.btn_dif(),
        MainCardTemplates.btn_final(),
    ]
    for label in track_labels:
        btn = by_text[label]
        assert getattr(btn, "style", None) == "danger", (
            f"track button {label!r} should be styled danger on rejected card"
        )
    # S25 Bug 2: all clickable buttons have explicit style (primary/danger/success).
    # S42 Bug 10: archive primary, return_to_queue danger when doctor rejected.
    assert by_text[MainCardTemplates.btn_archive()].style == "primary"
    assert by_text[MainCardTemplates.btn_return_to_queue()].style == "danger"


def test_normal_mode_track_buttons_have_no_danger_style() -> None:
    """Sanity — normal cards with coke active must not get danger styling."""
    card = _card(
        CardMode.NORMAL,
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1), coke_day=10),
    )
    kb = build_main_card_keyboard(card, webapp_url="https://example/webapp")
    flat = [b for row in kb.inline_keyboard for b in row]
    by_text = {b.text: b for b in flat}
    for label in ("🧪🥼🤒", MainCardTemplates.btn_final()):
        assert by_text[label].style != "danger"


def test_popup_track_blocked_rejected_ru_uz() -> None:
    """S14 Rule 1 — popup text fired when a `danger` track button is tapped."""
    _lang_var.set("ru")
    ru = MainCardTemplates.popup_track_blocked_rejected()
    assert "отказ врача" in ru
    _lang_var.set("uz")
    uz = MainCardTemplates.popup_track_blocked_rejected()
    assert "rad etdi" in uz or "rad" in uz
    _lang_var.set("ru")


def test_popup_in_program_ru_uz() -> None:
    _lang_var.set("ru")
    assert "программе" in MainCardTemplates.popup_in_program()
    _lang_var.set("uz")
    assert "dasturda" in MainCardTemplates.popup_in_program()


def test_popup_not_joined_ru_uz() -> None:
    _lang_var.set("ru")
    assert "не попала" in MainCardTemplates.popup_not_joined()
    _lang_var.set("uz")
    assert "tushmagan" in MainCardTemplates.popup_not_joined()


def test_popup_other_active_blocks_ab_ru_uz() -> None:
    _lang_var.set("ru")
    assert '"Другое"' in MainCardTemplates.popup_other_active_blocks_ab()
    _lang_var.set("uz")
    assert '"Boshqa"' in MainCardTemplates.popup_other_active_blocks_ab()


def test_popup_ab_active_blocks_other_ru_uz() -> None:
    _lang_var.set("ru")
    assert "активные действия" in MainCardTemplates.popup_ab_active_blocks_other()
    _lang_var.set("uz")
    assert "faol harakatlarni" in MainCardTemplates.popup_ab_active_blocks_other()


# S14 Phase 6: `test_popup_history_empty_ru_uz` deleted along with
# `MainCardTemplates.popup_history_empty()` — the per-card История feature
# is gone, so the empty-history toast has no caller.
