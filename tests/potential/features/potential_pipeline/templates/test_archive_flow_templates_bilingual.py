"""Bilingual UZ-branch tests for ArchiveFlowTemplates (Phase S6 Phase 8).

Mandatory per `templates.md §11`: every templates file MUST carry a test that
asserts the UZ branch via `_lang_var.set("uz")`. Verifies UZ ≠ RU for every
public translatable method.

The auto-criteria reason texts (`reason_age_ru` / `_uz`, etc.) are NOT
bilingual via `_t` — they're persisted into the JSONB event payload separately
per language, so each method is single-string by design. Those don't need
the UZ-branch test (covered by the auto_criteria suggestion tests instead).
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


def test_prompt_with_suggestions_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = ArchiveFlowTemplates.prompt_with_suggestions()
    assert "Arxivga" in text


def test_prompt_with_suggestions_ru_default() -> None:
    text = ArchiveFlowTemplates.prompt_with_suggestions()
    assert "В архив" in text


def test_prompt_no_suggestions_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = ArchiveFlowTemplates.prompt_no_suggestions()
    assert "Arxivga" in text
    assert "Sababni yozing" in text


def test_btn_manual_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.btn_manual() == "✏️ O'z sababim"


def test_btn_cancel_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.btn_cancel() == "◀ Orqaga"


def test_label_age_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.label_age(age=39) == "✅ Yosh 39"


def test_label_cesarean_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.label_cesarean(count=2) == "✅ Kesarcha 2"


def test_label_no_children_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert ArchiveFlowTemplates.label_no_children() == "✅ Bolalar yo'q"


def test_label_doctor_reject_reused_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = ArchiveFlowTemplates.label_doctor_reject_reused()
    assert "shifokor" in text.lower()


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


def test_text_confirm_substitutes_original_and_normalized(
    uz_lang: None,
) -> None:
    _ = uz_lang
    text = ArchiveFlowTemplates.text_confirm(original="abc", normalized="def")
    assert "abc" in text
    assert "def" in text


def test_text_llm_failed_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = ArchiveFlowTemplates.text_llm_failed(original="x")
    assert "Arxivga" in text
    assert "Avtomatik" in text
    assert "x" in text


def test_text_manual_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = ArchiveFlowTemplates.text_manual_prompt()
    assert "Arxivga" in text
    assert "to'g'ri yozing" in text.lower()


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
    assert "rsn" in uz
    assert "rsn" in ru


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


def test_all_translatable_methods_uz_differs_from_ru(
    uz_lang: None,
) -> None:
    """Spot-check: every translatable UI string differs between RU and UZ."""
    uz_strings = [
        ArchiveFlowTemplates.prompt_with_suggestions(),
        ArchiveFlowTemplates.prompt_no_suggestions(),
        ArchiveFlowTemplates.btn_manual(),
        ArchiveFlowTemplates.btn_cancel(),
        ArchiveFlowTemplates.label_age(age=17),
        ArchiveFlowTemplates.label_cesarean(count=2),
        ArchiveFlowTemplates.label_no_children(),
        ArchiveFlowTemplates.label_doctor_reject_reused(),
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
        ArchiveFlowTemplates.prompt_with_suggestions(),
        ArchiveFlowTemplates.prompt_no_suggestions(),
        ArchiveFlowTemplates.btn_manual(),
        ArchiveFlowTemplates.btn_cancel(),
        ArchiveFlowTemplates.label_age(age=17),
        ArchiveFlowTemplates.label_cesarean(count=2),
        ArchiveFlowTemplates.label_no_children(),
        ArchiveFlowTemplates.label_doctor_reject_reused(),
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
