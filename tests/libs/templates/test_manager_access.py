"""ManagerAccessTemplates bilingual coverage."""

from __future__ import annotations

import pytest

from libs.core.i18n import _lang_var
from libs.templates.manager_access import ManagerAccessTemplates


@pytest.mark.parametrize(
    ("method", "ru_expected", "uz_expected"),
    [
        ("no_access", "У вас нет доступа", "Sizda ruxsat yo'q"),
        ("deactivated", "Ваш доступ отключён", "Sizning ruxsatingiz bekor qilingan"),
    ],
)
def test_manager_access_templates_bilingual(
    method: str,
    ru_expected: str,
    uz_expected: str,
) -> None:
    fn = getattr(ManagerAccessTemplates, method)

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
    assert ManagerAccessTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]
    assert "__slots__" in ManagerAccessTemplates.__dict__
