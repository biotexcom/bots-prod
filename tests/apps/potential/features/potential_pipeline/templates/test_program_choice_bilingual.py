"""Bilingual coverage for S15b templates — UZ branch must differ from RU."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ProgramChoiceTemplates,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from libs.core.i18n import _lang_var


def test_validation_popup_ru() -> None:
    _lang_var.set("ru")
    text = MainCardTemplates.popup_validation_required()
    assert "анкет" in text.lower()
    assert "⚠️" in text


def test_validation_popup_uz_differs() -> None:
    _lang_var.set("ru")
    ru = MainCardTemplates.popup_validation_required()
    _lang_var.set("uz")
    uz = MainCardTemplates.popup_validation_required()
    assert ru != uz
    assert "⚠️" in uz


def test_program_choice_screen_title_ru_uz_differ() -> None:
    _lang_var.set("ru")
    ru = ProgramChoiceTemplates.screen_title()
    _lang_var.set("uz")
    uz = ProgramChoiceTemplates.screen_title()
    assert ru != uz


def test_program_choice_buttons_ru() -> None:
    # B3: re-iconed — 🤰 surrogate, 🤰🥚 surrogate+donor, 🥚 donor.
    _lang_var.set("ru")
    assert "🤰" in ProgramChoiceTemplates.btn_surrogate()
    assert "🤰🥚" in ProgramChoiceTemplates.btn_surrogate_donor()
    assert "🥚" in ProgramChoiceTemplates.btn_donor()
    assert "◀" in ProgramChoiceTemplates.btn_back()


def test_program_choice_buttons_uz_differ() -> None:
    _lang_var.set("ru")
    ru_surrogate = ProgramChoiceTemplates.btn_surrogate()
    ru_donor = ProgramChoiceTemplates.btn_surrogate_donor()
    ru_pure_donor = ProgramChoiceTemplates.btn_donor()
    _lang_var.set("uz")
    uz_surrogate = ProgramChoiceTemplates.btn_surrogate()
    uz_donor = ProgramChoiceTemplates.btn_surrogate_donor()
    uz_pure_donor = ProgramChoiceTemplates.btn_donor()
    assert ru_surrogate != uz_surrogate
    assert ru_donor != uz_donor
    assert ru_pure_donor != uz_pure_donor


def test_popup_donor_rejected_ru_uz() -> None:
    # B10: the rejection toast — UZ branch must be the real Uzbek string,
    # not a copy of the RU one (templates rule §11).
    _lang_var.set("ru")
    ru = ProgramChoiceTemplates.popup_donor_rejected()
    _lang_var.set("uz")
    uz = ProgramChoiceTemplates.popup_donor_rejected()
    assert "2-й врач" in ru
    assert "rad etdi" in uz
    assert ru != uz
