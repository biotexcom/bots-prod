from __future__ import annotations

from apps.potential.features.potential_pipeline.templates.period_templates import (
    CokeStopTemplates,
)
from libs.core.i18n import _lang_var


def test_auto_stop_reason_dif_ru() -> None:
    _lang_var.set("ru")
    assert CokeStopTemplates.auto_stop_reason("dif_injected") == (
        "**Причина закрытия:** был укол ДИФ"
    )


def test_auto_stop_reason_dif_uz() -> None:
    _lang_var.set("uz")
    assert CokeStopTemplates.auto_stop_reason("dif_injected") == (
        "**Yopilish sababi:** DIF ukoli qilindi"
    )


def test_auto_stop_reason_unknown_trigger_is_empty() -> None:
    _lang_var.set("ru")
    assert CokeStopTemplates.auto_stop_reason("flown") == ""
