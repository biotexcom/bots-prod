"""ContentFilterTemplates bilingual coverage."""

from __future__ import annotations

import pytest

from libs.core.i18n import _lang_var
from libs.templates.content_filter import ContentFilterTemplates


@pytest.mark.parametrize(
    ("method", "ru_expected", "uz_expected"),
    [
        (
            "use_menu_buttons",
            "👆 Используйте кнопки меню",
            "👆 Menyu tugmalaridan foydalaning",
        ),
        (
            "send_text",
            "✍️ Отправь текстом, пожалуйста",
            "✍️ Iltimos, matn yuboring",
        ),
        (
            "send_text_formal",
            "✍️ Отправьте, пожалуйста, текстом",
            "✍️ Iltimos, matn ko'rinishida yuboring",
        ),
    ],
)
def test_content_filter_templates_bilingual(
    method: str,
    ru_expected: str,
    uz_expected: str,
) -> None:
    fn = getattr(ContentFilterTemplates, method)

    token = _lang_var.set("ru")
    try:
        assert fn() == ru_expected
    finally:
        _lang_var.reset(token)

    token = _lang_var.set("uz")
    try:
        assert fn() == uz_expected
    finally:
        _lang_var.reset(token)


def test_translation_in_progress_text() -> None:
    text = ContentFilterTemplates.translation_in_progress()
    assert "!" not in text
    assert "модели" in text


def test_translation_in_progress_bilingual() -> None:
    token = _lang_var.set("uz")
    try:
        text = ContentFilterTemplates.translation_in_progress()
        assert "Model" in text
    finally:
        _lang_var.reset(token)


def test_dataclass_is_frozen_and_slots() -> None:
    assert ContentFilterTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]
    assert "__slots__" in ContentFilterTemplates.__dict__
