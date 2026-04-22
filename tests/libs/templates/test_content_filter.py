"""ContentFilterTemplates bilingual coverage."""

from __future__ import annotations

import pytest

from libs.i18n import _lang_var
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


def test_dataclass_is_frozen_and_slots() -> None:
    assert ContentFilterTemplates.__dataclass_params__.frozen is True
    assert "__slots__" in ContentFilterTemplates.__dict__
