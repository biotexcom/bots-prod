"""Bilingual UZ-branch tests for CallbackFlowTemplates (S17b).

Mandatory per `templates.md §11`: every templates file MUST carry a test that
asserts the UZ branch via `_lang_var.set("uz")`.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from apps.potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
)
from libs.core.i18n import _lang_var

_POPUP_LIMIT = 200


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


# --- S17b preconfirm grid labels ---


def test_label_ready_reason_ru() -> None:
    _lang_var.set("ru")
    assert CallbackFlowTemplates.label_ready_reason() == "📋 Готовая"


def test_label_ready_reason_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert CallbackFlowTemplates.label_ready_reason() == "📋 Tayyor"


def test_label_custom_reason_ru() -> None:
    _lang_var.set("ru")
    assert CallbackFlowTemplates.label_custom_reason() == "✏️ Своя"


def test_label_custom_reason_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert CallbackFlowTemplates.label_custom_reason() == "✏️ O'zimning"


def test_btn_cancel_label_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert CallbackFlowTemplates.btn_cancel_label() == "◀ Orqaga"


# --- S17b preconfirm prompt ---


def test_preconfirm_prompt_ru() -> None:
    _lang_var.set("ru")
    text = CallbackFlowTemplates.preconfirm_prompt()
    assert "↩️ В обзвон" in text
    assert "Выбери причину" not in text


def test_preconfirm_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.preconfirm_prompt()
    assert "Qo'ng'iroqlarga" in text
    assert "Sababni tanlang" not in text


def test_preconfirm_prompt_uz_differs_from_ru() -> None:
    _lang_var.set("ru")
    ru = CallbackFlowTemplates.preconfirm_prompt()
    _lang_var.set("uz")
    uz = CallbackFlowTemplates.preconfirm_prompt()
    assert uz != ru


# --- S17b red-button popup ---


def test_popup_no_ready_reason_ru() -> None:
    _lang_var.set("ru")
    text = CallbackFlowTemplates.popup_no_ready_reason()
    assert "Нет готовой причины" in text


def test_popup_no_ready_reason_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.popup_no_ready_reason()
    assert "Tarixda" in text


# --- S17b confirmation card ---


def test_confirmation_prompt_ru() -> None:
    _lang_var.set("ru")
    text = CallbackFlowTemplates.confirmation_prompt()
    assert "Вернуть в обзвон" in text


def test_confirmation_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.confirmation_prompt()
    assert "Qo'ng'iroqlarga qaytarilsinmi" in text


def test_confirmation_prompt_uz_differs_from_ru() -> None:
    _lang_var.set("ru")
    ru = CallbackFlowTemplates.confirmation_prompt()
    _lang_var.set("uz")
    uz = CallbackFlowTemplates.confirmation_prompt()
    assert uz != ru


def test_btn_confirm_yes_ru() -> None:
    _lang_var.set("ru")
    assert CallbackFlowTemplates.btn_confirm_yes() == "✅ Да"


def test_btn_confirm_yes_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert CallbackFlowTemplates.btn_confirm_yes() == "✅ Ha"


def test_btn_confirm_no_ru() -> None:
    _lang_var.set("ru")
    assert CallbackFlowTemplates.btn_confirm_no() == "❌ Нет"


def test_btn_confirm_no_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert CallbackFlowTemplates.btn_confirm_no() == "❌ Yo'q"


# --- existing methods kept: final confirm card ---


def test_confirm_card_text_uz_differs_from_ru() -> None:
    _lang_var.set("uz")
    uz = CallbackFlowTemplates.confirm_card_text(
        reason="rsn",
        available_from_iso="2026-05-21",
        returned_at_iso="2026-04-21",
    )
    _lang_var.set("ru")
    ru = CallbackFlowTemplates.confirm_card_text(
        reason="rsn",
        available_from_iso="2026-05-21",
        returned_at_iso="2026-04-21",
    )
    assert uz != ru
    assert "Вернули в обзвон 2026-04-21" in ru
    assert "rsn" in ru
    assert "rsn" in uz


def test_btn_back_to_list_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert CallbackFlowTemplates.btn_back_to_list() == "◀ Ro'yxatga qaytish"


# --- existing popups ---


def test_popup_blocked_by_rejected_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.popup_blocked_by_rejected()
    assert "shifokor" in text.lower()


def test_popup_save_failed_retry_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.popup_save_failed_retry()
    assert "Saqlash" in text or "saqlash" in text.lower()


def test_popup_already_returned_ru() -> None:
    assert CallbackFlowTemplates.popup_already_returned() == "⚠️ Уже вернулась в обзвон"


def test_popup_already_returned_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.popup_already_returned()
    assert text == "⚠️ Allaqachon qo'ng'iroqqa qaytgan"


# --- popup 200-char cap ---


@pytest.mark.parametrize(
    "method_name",
    [
        "popup_blocked_by_rejected",
        "popup_save_failed_retry",
        "popup_no_ready_reason",
        "popup_already_returned",
    ],
)
def test_popup_text_under_200_chars(method_name: str) -> None:
    method = getattr(CallbackFlowTemplates, method_name)
    for lang in ("ru", "uz"):
        _lang_var.set(lang)
        text: str = method()
        utf16_units = len(text.encode("utf-16-le")) // 2
        assert utf16_units <= _POPUP_LIMIT, (
            f"{method_name} ({lang}) too long: {utf16_units} > {_POPUP_LIMIT}"
        )


# --- spot check: all translatable methods differ between RU and UZ ---


def test_all_translatable_methods_uz_differs_from_ru() -> None:
    _lang_var.set("uz")
    uz_strings = [
        CallbackFlowTemplates.label_ready_reason(),
        CallbackFlowTemplates.label_custom_reason(),
        CallbackFlowTemplates.btn_cancel_label(),
        CallbackFlowTemplates.preconfirm_prompt(),
        CallbackFlowTemplates.popup_no_ready_reason(),
        CallbackFlowTemplates.confirmation_prompt(),
        CallbackFlowTemplates.btn_confirm_yes(),
        CallbackFlowTemplates.btn_confirm_no(),
        CallbackFlowTemplates.text_prompt(),
        CallbackFlowTemplates.btn_save(),
        CallbackFlowTemplates.btn_back_to_list(),
        CallbackFlowTemplates.popup_blocked_by_rejected(),
        CallbackFlowTemplates.popup_save_failed_retry(),
        CallbackFlowTemplates.confirm_card_text(
            reason="r",
            available_from_iso="i1",
            returned_at_iso="i2",
        ),
    ]
    _lang_var.set("ru")
    ru_strings = [
        CallbackFlowTemplates.label_ready_reason(),
        CallbackFlowTemplates.label_custom_reason(),
        CallbackFlowTemplates.btn_cancel_label(),
        CallbackFlowTemplates.preconfirm_prompt(),
        CallbackFlowTemplates.popup_no_ready_reason(),
        CallbackFlowTemplates.confirmation_prompt(),
        CallbackFlowTemplates.btn_confirm_yes(),
        CallbackFlowTemplates.btn_confirm_no(),
        CallbackFlowTemplates.text_prompt(),
        CallbackFlowTemplates.btn_save(),
        CallbackFlowTemplates.btn_back_to_list(),
        CallbackFlowTemplates.popup_blocked_by_rejected(),
        CallbackFlowTemplates.popup_save_failed_retry(),
        CallbackFlowTemplates.confirm_card_text(
            reason="r",
            available_from_iso="i1",
            returned_at_iso="i2",
        ),
    ]
    for uz, ru in zip(uz_strings, ru_strings, strict=True):
        assert uz != ru, f"UZ matched RU verbatim for {uz!r}"
