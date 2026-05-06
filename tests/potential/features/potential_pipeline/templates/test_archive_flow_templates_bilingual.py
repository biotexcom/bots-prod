"""Bilingual UZ-branch tests for ArchiveFlowTemplates (S17a).

Mandatory per `templates.md §11`: every templates file MUST carry a test that
asserts the UZ branch via `_lang_var.set("uz")`. Verifies UZ ≠ RU for every
public translatable method.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.archive_flow import (
    ArchiveFlowTemplates,
)


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


# --- S17a 6-button labels ---


def test_label_ready_reason_ru() -> None:
    assert ArchiveFlowTemplates.label_ready_reason() == "📋 Готовая"


def test_label_ready_reason_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.label_ready_reason() == "📋 Tayyor"


def test_label_custom_reason_ru() -> None:
    assert ArchiveFlowTemplates.label_custom_reason() == "✏️ Своя"


def test_label_custom_reason_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.label_custom_reason() == "✏️ O'zimning"


def test_label_age_ru() -> None:
    assert ArchiveFlowTemplates.label_age() == "👴 Возраст"


def test_label_age_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.label_age() == "👴 Yosh"


def test_label_cesarean_ru() -> None:
    assert ArchiveFlowTemplates.label_cesarean() == "✂️ Кесарево"


def test_label_cesarean_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.label_cesarean() == "✂️ Kesarcha"


def test_label_no_children_ru() -> None:
    assert ArchiveFlowTemplates.label_no_children() == "👶 Без детей"


def test_label_no_children_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.label_no_children() == "👶 Bolalar yo'q"


# --- Simplified reason texts ---


def test_reason_age_simplified() -> None:
    assert ArchiveFlowTemplates.reason_age_ru() == "Возраст"
    assert ArchiveFlowTemplates.reason_age_uz() == "Yosh"


def test_reason_cesarean_simplified() -> None:
    assert ArchiveFlowTemplates.reason_cesarean_ru() == "Кесарево"
    assert ArchiveFlowTemplates.reason_cesarean_uz() == "Kesarcha"


def test_reason_no_children_simplified() -> None:
    assert ArchiveFlowTemplates.reason_no_children_ru() == "Без детей"
    assert ArchiveFlowTemplates.reason_no_children_uz() == "Bolalar yo'q"


# --- Red-button popups ---


def test_popup_no_ready_reason_ru() -> None:
    result = ArchiveFlowTemplates.popup_no_ready_reason()
    assert "Нет готовой причины" in result


def test_popup_no_ready_reason_uz(uz_lang: None) -> None:
    _ = uz_lang
    result = ArchiveFlowTemplates.popup_no_ready_reason()
    assert "tayyor sabab yo'q" in result.lower()


def test_popup_age_normal_ru() -> None:
    result = ArchiveFlowTemplates.popup_age_normal()
    assert "Возраст в норме" in result


def test_popup_cesarean_low_ru() -> None:
    result = ArchiveFlowTemplates.popup_cesarean_low()
    assert "Меньше 2 кесаревых" in result


def test_popup_has_children_ru() -> None:
    result = ArchiveFlowTemplates.popup_has_children()
    assert "Есть дети" in result


# --- Preconfirm prompt ---


def test_preconfirm_prompt_ru() -> None:
    result = ArchiveFlowTemplates.preconfirm_prompt()
    assert "Архив" in result
    assert "Выбери причину" in result


def test_preconfirm_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    result = ArchiveFlowTemplates.preconfirm_prompt()
    assert "Arxiv" in result
    assert "Sababni tanlang" in result


# --- Confirmation card ---


def test_confirmation_prompt_ru() -> None:
    result = ArchiveFlowTemplates.confirmation_prompt()
    assert "Архивировать" in result


def test_confirmation_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    result = ArchiveFlowTemplates.confirmation_prompt()
    assert "Arxivlanadimi" in result


def test_btn_confirm_yes_ru() -> None:
    assert ArchiveFlowTemplates.btn_confirm_yes() == "✅ Да"


def test_btn_confirm_yes_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.btn_confirm_yes() == "✅ Ha"


def test_btn_confirm_no_ru() -> None:
    assert ArchiveFlowTemplates.btn_confirm_no() == "❌ Нет"


def test_btn_confirm_no_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.btn_confirm_no() == "❌ Yo'q"


# --- Existing templates (kept from Phase S6) ---


def test_btn_cancel_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.btn_cancel() == "◀ Orqaga"


def test_text_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = ArchiveFlowTemplates.text_prompt()
    assert "Arxivga" in text
    assert "Sababni yozing" in text


def test_text_confirm_uz_differs_from_ru(uz_lang: None) -> None:
    _ = uz_lang
    uz = ArchiveFlowTemplates.text_confirm(original="abc", normalized="def")
    _lang_var.set("ru")
    ru = ArchiveFlowTemplates.text_confirm(original="abc", normalized="def")
    assert uz != ru
    assert "Yozdingiz" in uz
    assert "Ты написала" in ru


def test_text_llm_failed_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = ArchiveFlowTemplates.text_llm_failed(original="x")
    assert "Arxivga" in text
    assert "Avtomatik" in text


def test_text_manual_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = ArchiveFlowTemplates.text_manual_prompt()
    assert "Arxivga" in text


def test_btn_save_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.btn_save() == "✅ Saqlash"


def test_btn_edit_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.btn_edit() == "✏️ To'g'irlash"


def test_confirm_card_uz_differs_from_ru(uz_lang: None) -> None:
    _ = uz_lang
    uz = ArchiveFlowTemplates.confirm_card(archived_iso="2026-04-25", reason="rsn")
    _lang_var.set("ru")
    ru = ArchiveFlowTemplates.confirm_card(archived_iso="2026-04-25", reason="rsn")
    assert uz != ru
    assert "arxivda" in uz.lower()
    assert "В архиве" in ru


def test_btn_back_to_list_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.btn_back_to_list() == "◀ Ro'yxatga qaytish"


def test_popup_already_archived_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = ArchiveFlowTemplates.popup_already_archived()
    assert "arxivda" in text.lower()


def test_popup_archive_failed_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = ArchiveFlowTemplates.popup_archive_failed()
    assert "arxivlashning" in text.lower()


def test_all_translatable_methods_uz_differs_from_ru(uz_lang: None) -> None:
    """Spot-check: every translatable UI string differs between RU and UZ."""
    uz_strings = [
        ArchiveFlowTemplates.label_ready_reason(),
        ArchiveFlowTemplates.label_custom_reason(),
        ArchiveFlowTemplates.label_age(),
        ArchiveFlowTemplates.label_cesarean(),
        ArchiveFlowTemplates.label_no_children(),
        ArchiveFlowTemplates.btn_cancel(),
        ArchiveFlowTemplates.preconfirm_prompt(),
        ArchiveFlowTemplates.confirmation_prompt(),
        ArchiveFlowTemplates.btn_confirm_yes(),
        ArchiveFlowTemplates.btn_confirm_no(),
        ArchiveFlowTemplates.popup_no_ready_reason(),
        ArchiveFlowTemplates.popup_age_normal(),
        ArchiveFlowTemplates.popup_cesarean_low(),
        ArchiveFlowTemplates.popup_has_children(),
        ArchiveFlowTemplates.text_prompt(),
        ArchiveFlowTemplates.text_manual_prompt(),
        ArchiveFlowTemplates.text_llm_failed(original="x"),
        ArchiveFlowTemplates.btn_save(),
        ArchiveFlowTemplates.btn_edit(),
        ArchiveFlowTemplates.btn_back_to_list(),
        ArchiveFlowTemplates.popup_already_archived(),
        ArchiveFlowTemplates.popup_archive_failed(),
    ]
    _lang_var.set("ru")
    ru_strings = [
        ArchiveFlowTemplates.label_ready_reason(),
        ArchiveFlowTemplates.label_custom_reason(),
        ArchiveFlowTemplates.label_age(),
        ArchiveFlowTemplates.label_cesarean(),
        ArchiveFlowTemplates.label_no_children(),
        ArchiveFlowTemplates.btn_cancel(),
        ArchiveFlowTemplates.preconfirm_prompt(),
        ArchiveFlowTemplates.confirmation_prompt(),
        ArchiveFlowTemplates.btn_confirm_yes(),
        ArchiveFlowTemplates.btn_confirm_no(),
        ArchiveFlowTemplates.popup_no_ready_reason(),
        ArchiveFlowTemplates.popup_age_normal(),
        ArchiveFlowTemplates.popup_cesarean_low(),
        ArchiveFlowTemplates.popup_has_children(),
        ArchiveFlowTemplates.text_prompt(),
        ArchiveFlowTemplates.text_manual_prompt(),
        ArchiveFlowTemplates.text_llm_failed(original="x"),
        ArchiveFlowTemplates.btn_save(),
        ArchiveFlowTemplates.btn_edit(),
        ArchiveFlowTemplates.btn_back_to_list(),
        ArchiveFlowTemplates.popup_already_archived(),
        ArchiveFlowTemplates.popup_archive_failed(),
    ]
    for uz, ru in zip(uz_strings, ru_strings, strict=True):
        assert uz != ru, f"UZ matched RU verbatim for {uz!r}"
