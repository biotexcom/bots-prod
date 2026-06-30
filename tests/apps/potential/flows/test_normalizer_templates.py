from __future__ import annotations

from apps.potential.flows.normalizer_templates import NormalizerBannerTemplates
from libs.core.i18n import _lang_var


def test_could_not_process_ru() -> None:
    token = _lang_var.set("ru")
    try:
        text = NormalizerBannerTemplates.could_not_process()
        assert "Не получилось обработать" in text
        assert "Отмена" in text
    finally:
        _lang_var.reset(token)


def test_could_not_process_uz() -> None:
    token = _lang_var.set("uz")
    try:
        text = NormalizerBannerTemplates.could_not_process()
        assert "Qayta ishlab bo'lmadi" in text
        assert "Bekor qilish" in text
    finally:
        _lang_var.reset(token)
