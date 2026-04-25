"""Bilingual UZ-branch tests for CallbackFlowTemplates (Phase S6 Phase 9).

Mandatory per `templates.md §11`: every templates file MUST carry a test that
asserts the UZ branch via `_lang_var.set("uz")`. Verifies UZ ≠ RU for every
public translatable method, plus the 200-char Telegram callback-toast limit
on every popup string.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.flows.preconfirm import Suggestion
from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
)

# Telegram answerCallbackQuery `text` cap is 200 UTF-16 code units.
_POPUP_LIMIT = 200


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def _suggestion() -> Suggestion:
    return Suggestion(
        code="history_last",
        label="побочки, тошнота",
        reason_ru="побочки, тошнота",
        reason_uz="yon ta'sirlar, ko'ngil aynishi",
    )


# --- prompt_text ----


def test_prompt_text_no_suggestion_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.prompt_text(suggestion=None)
    assert "Tarixda" in text
    assert "Sababni yozing" in text


def test_prompt_text_no_suggestion_uz_differs_from_ru() -> None:
    _lang_var.set("ru")
    ru = CallbackFlowTemplates.prompt_text(suggestion=None)
    _lang_var.set("uz")
    uz = CallbackFlowTemplates.prompt_text(suggestion=None)
    assert uz != ru
    assert "Вернуть в обзвон" in ru


def test_prompt_text_with_suggestion_uses_uz_reason(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.prompt_text(suggestion=_suggestion())
    assert "yon ta'sirlar" in text
    assert "Oxirgi sabab" in text


def test_prompt_text_with_suggestion_uz_differs_from_ru() -> None:
    sug = _suggestion()
    _lang_var.set("ru")
    ru = CallbackFlowTemplates.prompt_text(suggestion=sug)
    _lang_var.set("uz")
    uz = CallbackFlowTemplates.prompt_text(suggestion=sug)
    assert uz != ru
    assert "побочки, тошнота" in ru


# --- buttons ----


def test_manual_button_label_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert CallbackFlowTemplates.manual_button_label() == "✏️ O'z sababim"


def test_btn_cancel_label_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert CallbackFlowTemplates.btn_cancel_label() == "◀ Orqaga"


def test_btn_use_history_label_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.btn_use_history_label(_suggestion())
    assert "Shu sababdan" in text


def test_btn_use_history_label_uz_differs_from_ru() -> None:
    sug = _suggestion()
    _lang_var.set("ru")
    ru = CallbackFlowTemplates.btn_use_history_label(sug)
    _lang_var.set("uz")
    uz = CallbackFlowTemplates.btn_use_history_label(sug)
    assert uz != ru


# --- inner text-input ----


def test_text_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.text_prompt()
    assert "Qo'ng'iroqlarga" in text
    assert "Sababni yozing" in text


def test_text_confirm_uz_differs_from_ru() -> None:
    _lang_var.set("uz")
    uz = CallbackFlowTemplates.text_confirm(original="abc", normalized="def")
    _lang_var.set("ru")
    ru = CallbackFlowTemplates.text_confirm(original="abc", normalized="def")
    assert uz != ru
    assert "Yozdingiz" in uz
    assert "Ты написала" in ru


def test_text_confirm_substitutes_original_and_normalized(
    uz_lang: None,
) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.text_confirm(original="abc", normalized="def")
    assert "abc" in text
    assert "def" in text


def test_text_llm_failed_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.text_llm_failed(original="x")
    assert "Avtomatik" in text
    assert "x" in text


def test_text_manual_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.text_manual_prompt()
    assert "Qo'ng'iroqlarga" in text


def test_btn_save_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert CallbackFlowTemplates.btn_save() == "✅ Saqlash"


def test_btn_edit_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert CallbackFlowTemplates.btn_edit() == "✏️ To'g'irlash"


# --- final confirm card ----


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
    assert "Перезвонят после: 2026-05-21" in ru
    assert "rsn" in ru
    assert "rsn" in uz
    assert "2026-05-21" in uz


def test_btn_back_to_list_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert CallbackFlowTemplates.btn_back_to_list() == "◀ Ro'yxatga qaytish"


# --- popups + 200-char cap ----


def test_popup_blocked_by_rejected_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.popup_blocked_by_rejected()
    assert "shifokor" in text.lower()
    assert "arxiv" in text.lower()


def test_popup_blocked_by_rejected_uz_differs_from_ru() -> None:
    _lang_var.set("ru")
    ru = CallbackFlowTemplates.popup_blocked_by_rejected()
    _lang_var.set("uz")
    uz = CallbackFlowTemplates.popup_blocked_by_rejected()
    assert uz != ru


def test_popup_save_failed_retry_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CallbackFlowTemplates.popup_save_failed_retry()
    assert "Saqlash" in text or "saqlash" in text.lower()


@pytest.mark.parametrize(
    "method_name",
    [
        "popup_blocked_by_rejected",
        "popup_save_failed_retry",
    ],
)
def test_popup_text_under_200_chars(method_name: str) -> None:
    """Bot API answerCallbackQuery `text` cap is 200 UTF-16 code units.

    UTF-16 code-units = `len(text.encode('utf-16-le')) // 2` -- safest
    measurement matching what Telegram counts.
    """
    method = getattr(CallbackFlowTemplates, method_name)
    for lang in ("ru", "uz"):
        _lang_var.set(lang)
        text: str = method()
        utf16_units = len(text.encode("utf-16-le")) // 2
        assert utf16_units <= _POPUP_LIMIT, (
            f"{method_name} ({lang}) too long: {utf16_units} > {_POPUP_LIMIT}"
        )


# --- spot check ----


def test_all_translatable_methods_uz_differs_from_ru() -> None:
    """Spot-check: every translatable UI string differs between RU and UZ."""
    sug = _suggestion()
    _lang_var.set("uz")
    uz_strings = [
        CallbackFlowTemplates.prompt_text(suggestion=None),
        CallbackFlowTemplates.prompt_text(suggestion=sug),
        CallbackFlowTemplates.manual_button_label(),
        CallbackFlowTemplates.btn_cancel_label(),
        CallbackFlowTemplates.btn_use_history_label(sug),
        CallbackFlowTemplates.text_prompt(),
        CallbackFlowTemplates.text_manual_prompt(),
        CallbackFlowTemplates.text_llm_failed(original="x"),
        CallbackFlowTemplates.btn_save(),
        CallbackFlowTemplates.btn_edit(),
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
        CallbackFlowTemplates.prompt_text(suggestion=None),
        CallbackFlowTemplates.prompt_text(suggestion=sug),
        CallbackFlowTemplates.manual_button_label(),
        CallbackFlowTemplates.btn_cancel_label(),
        CallbackFlowTemplates.btn_use_history_label(sug),
        CallbackFlowTemplates.text_prompt(),
        CallbackFlowTemplates.text_manual_prompt(),
        CallbackFlowTemplates.text_llm_failed(original="x"),
        CallbackFlowTemplates.btn_save(),
        CallbackFlowTemplates.btn_edit(),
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
