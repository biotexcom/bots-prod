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
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


def _card(
    mode: CardMode,
    *,
    contact_id: int = 42,
    track_a: PeriodTrackState | None = None,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
) -> MagicMock:
    """Lightweight stub PotentialCardData for keyboard-build assertions."""
    card = MagicMock()
    card.mode = mode
    card.final = None
    card.track_a = track_a if track_a is not None else PeriodTrackState()
    card.track_b = track_b if track_b is not None else AnalysisTrackState()
    card.track_c = track_c if track_c is not None else OtherTrackState()
    card.events = []
    card.contact = MagicMock()
    card.contact.id = contact_id
    card.contact.name = "Test"
    card.contact.age = None
    card.contact.city = None
    card.contact.height = None
    card.contact.weight = None
    card.contact.blood_type = None
    card.contact.children_count = None
    card.contact.cesarean_count = None
    card.phones = []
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
    """S14 Rule 1 — body shows Track B `❌ 1-й врач` line, no banner."""
    card = _card(CardMode.REJECTED, track_b=_doctor_rejected_track_b())
    text = build_main_card_text(card)
    assert "❌ <b>1-й врач</b>" in text
    # Legacy banner phrasing must be gone.
    assert "Не подходит по анализам" not in text
    # Bilingual UZ check — `1-shifokor` is the UZ counterpart of `1-й врач`.
    _lang_var.set("uz")
    text_uz = build_main_card_text(card)
    assert "❌ <b>1-shifokor</b>" in text_uz
    _lang_var.set("ru")


def test_doctor_rejected_card_keyboard_has_8_buttons_with_danger_track_buttons() -> (
    None
):
    """S14 Rule 1 — standard 8-button keyboard, track-action buttons red."""
    card = _card(CardMode.REJECTED, track_b=_doctor_rejected_track_b())
    kb = build_main_card_keyboard(card, webapp_url="https://example/webapp")
    flat = [b for row in kb.inline_keyboard for b in row]
    # Standard layout: 4 track + history + edit + return + archive + back = 9.
    assert len(flat) == 9
    by_text = {b.text: b for b in flat}
    track_labels = [
        MainCardTemplates.btn_period(),
        MainCardTemplates.btn_analyses(),
        MainCardTemplates.btn_other(),
        MainCardTemplates.btn_final(),
    ]
    for label in track_labels:
        btn = by_text[label]
        assert getattr(btn, "style", None) == "danger", (
            f"track button {label!r} should be styled danger on rejected card"
        )
    # Manager-finalisation buttons stay primary (no style attr).
    assert getattr(by_text[MainCardTemplates.btn_archive()], "style", None) is None
    assert (
        getattr(by_text[MainCardTemplates.btn_return_to_queue()], "style", None) is None
    )


def test_normal_mode_track_buttons_have_no_danger_style() -> None:
    """Sanity — normal cards must not get the danger styling accidentally."""
    card = _card(CardMode.NORMAL)
    kb = build_main_card_keyboard(card, webapp_url="https://example/webapp")
    flat = [b for row in kb.inline_keyboard for b in row]
    by_text = {b.text: b for b in flat}
    for label in (
        MainCardTemplates.btn_period(),
        MainCardTemplates.btn_analyses(),
        MainCardTemplates.btn_other(),
        MainCardTemplates.btn_final(),
    ):
        assert getattr(by_text[label], "style", None) is None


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


def test_popup_history_empty_ru_uz() -> None:
    """S7 replacement for popup_history_coming_soon — shown when card has no
    events besides added_to_pipeline."""
    _lang_var.set("ru")
    assert "История пустая" in MainCardTemplates.popup_history_empty()
    _lang_var.set("uz")
    assert "Tarix bo'sh" in MainCardTemplates.popup_history_empty()
