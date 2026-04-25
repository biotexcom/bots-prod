"""Bilingual UZ-branch tests for FinaleNotJoinedTemplates (Phase S6 Phase 7).

Mandatory per `templates.md §11`: every templates file MUST carry a test that
asserts the UZ branch via `_lang_var.set("uz")`. Asserts UZ ≠ RU for every
public method on the dataclass.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.finale_not_joined import (
    FinaleNotJoinedTemplates,
)


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = FinaleNotJoinedTemplates.prompt()
    assert "Dasturga tushmadi" in text
    assert "Sababini yozing" in text


def test_prompt_ru_default() -> None:
    text = FinaleNotJoinedTemplates.prompt()
    assert "Не попала в программу" in text
    assert "Напиши причину" in text


def test_confirm_uz_differs_from_ru(uz_lang: None) -> None:
    _ = uz_lang
    uz = FinaleNotJoinedTemplates.confirm(original="abc", normalized="def")
    # Reset to RU
    _lang_var.set("ru")
    ru = FinaleNotJoinedTemplates.confirm(original="abc", normalized="def")
    assert uz != ru
    assert "Yozdingiz" in uz
    assert "Ты написала" in ru


def test_confirm_substitutes_original_and_normalized(uz_lang: None) -> None:
    _ = uz_lang
    text = FinaleNotJoinedTemplates.confirm(original="abc", normalized="def")
    assert "abc" in text
    assert "def" in text


def test_llm_failed_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = FinaleNotJoinedTemplates.llm_failed(original="x")
    assert "Dasturga tushmadi" in text
    assert "Avtomatik" in text
    assert "x" in text


def test_manual_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = FinaleNotJoinedTemplates.manual_prompt()
    assert "Dasturga tushmadi" in text
    assert "to'g'ri yozing" in text.lower()


def test_btn_save_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert FinaleNotJoinedTemplates.btn_save() == "✅ Saqlash"


def test_btn_edit_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert FinaleNotJoinedTemplates.btn_edit() == "✏️ To'g'irlash"


def test_btn_cancel_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert FinaleNotJoinedTemplates.btn_cancel() == "◀ Bekor qilish"


def test_all_methods_uz_differs_from_ru(uz_lang: None) -> None:
    """Spot-check: every UI string differs between RU and UZ branches."""
    uz_strings = [
        FinaleNotJoinedTemplates.prompt(),
        FinaleNotJoinedTemplates.manual_prompt(),
        FinaleNotJoinedTemplates.llm_failed(original="x"),
        FinaleNotJoinedTemplates.btn_save(),
        FinaleNotJoinedTemplates.btn_edit(),
        FinaleNotJoinedTemplates.btn_cancel(),
    ]
    _lang_var.set("ru")
    ru_strings = [
        FinaleNotJoinedTemplates.prompt(),
        FinaleNotJoinedTemplates.manual_prompt(),
        FinaleNotJoinedTemplates.llm_failed(original="x"),
        FinaleNotJoinedTemplates.btn_save(),
        FinaleNotJoinedTemplates.btn_edit(),
        FinaleNotJoinedTemplates.btn_cancel(),
    ]
    for uz, ru in zip(uz_strings, ru_strings, strict=True):
        assert uz != ru, f"UZ matched RU verbatim for {uz!r}"
