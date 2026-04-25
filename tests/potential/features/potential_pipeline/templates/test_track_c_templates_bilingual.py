"""Bilingual coverage for Track C templates: UZ != RU + plural forms."""

from __future__ import annotations

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.track_c import (
    OtherCancelTemplates,
    OtherFlowTemplates,
    SubOtherTemplates,
)


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


def _both(callable_) -> tuple[str, str]:  # type: ignore[no-untyped-def]
    """Return (RU, UZ) by setting `_lang_var` and calling the template."""
    _lang_var.set("ru")
    ru = callable_()
    _lang_var.set("uz")
    uz = callable_()
    return ru, uz


def test_sub_other_buttons_bilingual() -> None:
    for cb in (
        SubOtherTemplates.btn_done,
        SubOtherTemplates.btn_reschedule,
        SubOtherTemplates.btn_cancel,
        SubOtherTemplates.btn_back,
        SubOtherTemplates.btn_cancel_step,
        SubOtherTemplates.picker_title_reschedule,
    ):
        ru, uz = _both(cb)
        assert ru != uz, f"{cb.__name__} RU == UZ"


def test_sub_other_header_bilingual() -> None:
    _lang_var.set("ru")
    ru = SubOtherTemplates.header(description="Кредит", end_iso="30.04.2026")
    _lang_var.set("uz")
    uz = SubOtherTemplates.header(description="Кредит", end_iso="30.04.2026")
    assert ru != uz
    assert "до 30.04.2026" in ru
    assert "30.04.2026 gacha" in uz


def test_sub_other_header_with_extension_bilingual() -> None:
    _lang_var.set("ru")
    ru = SubOtherTemplates.header_with_extension(
        description="Кредит",
        end_iso="30.04.2026",
        count_word="1 раз",
    )
    _lang_var.set("uz")
    uz = SubOtherTemplates.header_with_extension(
        description="Кредит",
        end_iso="30.04.2026",
        count_word="1 marta",
    )
    assert ru != uz


def test_extension_count_suffix_plural_ru() -> None:
    _lang_var.set("ru")
    assert SubOtherTemplates.extension_count_suffix(1) == "1 раз"
    assert SubOtherTemplates.extension_count_suffix(2) == "2 раза"
    assert SubOtherTemplates.extension_count_suffix(5) == "5 раз"


def test_extension_count_suffix_uz() -> None:
    _lang_var.set("uz")
    assert SubOtherTemplates.extension_count_suffix(1) == "1 marta"
    assert SubOtherTemplates.extension_count_suffix(5) == "5 marta"


def test_hint_more_than_3_days_plural_variants() -> None:
    _lang_var.set("ru")
    # 3 days -> "3 дня" (few)
    assert "3 дня" in SubOtherTemplates.hint_more_than_3_days(3)
    # 5 days -> "5 дней" (many)
    assert "5 дней" in SubOtherTemplates.hint_more_than_3_days(5)


def test_hint_1_to_2_days_plural_variants() -> None:
    _lang_var.set("ru")
    # 1 day -> "день" (one)
    assert "1 день" in SubOtherTemplates.hint_1_to_2_days(1)
    # 2 days -> "дня" (few)
    assert "2 дня" in SubOtherTemplates.hint_1_to_2_days(2)


def test_hint_today_bilingual() -> None:
    ru, uz = _both(SubOtherTemplates.hint_today)
    assert ru != uz
    assert "Сегодня" in ru
    assert "Bugun" in uz


def test_hint_overdue_bilingual() -> None:
    _lang_var.set("ru")
    ru = SubOtherTemplates.hint_overdue_1_to_7(3)
    _lang_var.set("uz")
    uz = SubOtherTemplates.hint_overdue_1_to_7(3)
    assert ru != uz

    _lang_var.set("ru")
    ru8 = SubOtherTemplates.hint_overdue_8_plus(10)
    _lang_var.set("uz")
    uz8 = SubOtherTemplates.hint_overdue_8_plus(10)
    assert ru8 != uz8


def test_other_flow_templates_bilingual() -> None:
    """Entry compound flow texts."""
    _lang_var.set("ru")
    ru_prompt = OtherFlowTemplates.prompt_text(1, 2, "ru")
    _lang_var.set("uz")
    uz_prompt = OtherFlowTemplates.prompt_text(1, 2, "uz")
    assert ru_prompt != uz_prompt

    _lang_var.set("ru")
    ru_confirm = OtherFlowTemplates.confirm_text(
        1,
        2,
        "ru",
        original="x",
        normalized="y",
    )
    _lang_var.set("uz")
    uz_confirm = OtherFlowTemplates.confirm_text(
        1,
        2,
        "uz",
        original="x",
        normalized="y",
    )
    assert ru_confirm != uz_confirm

    _lang_var.set("ru")
    ru_manual = OtherFlowTemplates.manual_prompt_text(1, 2, "ru")
    _lang_var.set("uz")
    uz_manual = OtherFlowTemplates.manual_prompt_text(1, 2, "uz")
    assert ru_manual != uz_manual

    _lang_var.set("ru")
    ru_failed = OtherFlowTemplates.llm_failed_text(
        1,
        2,
        "ru",
        original="x",
        normalized="y",
    )
    _lang_var.set("uz")
    uz_failed = OtherFlowTemplates.llm_failed_text(
        1,
        2,
        "uz",
        original="x",
        normalized="y",
    )
    assert ru_failed != uz_failed

    _lang_var.set("ru")
    ru_cal = OtherFlowTemplates.calendar_title("кредит")
    _lang_var.set("uz")
    uz_cal = OtherFlowTemplates.calendar_title("кредит")
    assert ru_cal != uz_cal


def test_other_flow_buttons_bilingual() -> None:
    for cb in (
        OtherFlowTemplates.btn_save,
        OtherFlowTemplates.btn_edit,
        OtherFlowTemplates.btn_cancel,
    ):
        ru, uz = _both(cb)
        assert ru != uz, f"{cb.__name__} RU == UZ"


def test_other_cancel_templates_bilingual() -> None:
    """Cancel reason flow texts."""
    for nullary in (
        OtherCancelTemplates.prompt,
        OtherCancelTemplates.manual_prompt,
        OtherCancelTemplates.btn_save,
        OtherCancelTemplates.btn_edit,
        OtherCancelTemplates.btn_cancel,
    ):
        ru, uz = _both(nullary)
        assert ru != uz, f"{nullary.__name__} RU == UZ"

    _lang_var.set("ru")
    ru_confirm = OtherCancelTemplates.confirm(original="x", normalized="y")
    _lang_var.set("uz")
    uz_confirm = OtherCancelTemplates.confirm(original="x", normalized="y")
    assert ru_confirm != uz_confirm

    _lang_var.set("ru")
    ru_failed = OtherCancelTemplates.llm_failed(original="x")
    _lang_var.set("uz")
    uz_failed = OtherCancelTemplates.llm_failed(original="x")
    assert ru_failed != uz_failed
