"""Render: DB contacts show 📇 (no numbers); single always-visible next_batch button."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.features.trainee.render_batch import (
    build_batch_content,
    build_batch_keyboard,
)
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult, Disposition
from libs.i18n import _lang_var
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID

_CARD_INDEX_ICON = "\U0001f4c7"  # 📇


def _all_buttons(kb: InlineKeyboardMarkup) -> list[InlineKeyboardButton]:
    return [b for row in kb.inline_keyboard for b in row]


def _contact_buttons(kb: InlineKeyboardMarkup) -> list[InlineKeyboardButton]:
    return [
        b for b in _all_buttons(kb) if b.callback_data and "contact" in b.callback_data
    ]


def test_non_fresh_contacts_render_card_index_icon() -> None:
    batch = [11, 12]
    states = {11: ContactState(), 12: ContactState()}
    kb = build_batch_keyboard(batch, states)
    contact_btns = _contact_buttons(kb)
    assert len(contact_btns) == 2
    assert all(b.text == _CARD_INDEX_ICON for b in contact_btns)  # 📇, no numbers


def test_fresh_ad_keeps_custom_emoji_no_index() -> None:
    batch = [11]
    states = {11: ContactState()}
    kb = build_batch_keyboard(batch, states, fresh_ad_ids=frozenset({11}))
    btn = _contact_buttons(kb)[0]
    assert btn.icon_custom_emoji_id == TELEGRAM_EMOJI_ID
    assert btn.text == " "


def test_colour_precedence_unchanged() -> None:
    batch = [11]
    trash = ContactState(
        disposition=Disposition.WRONG_NUMBER, result=CallResult.NOANSWER
    )
    kb = build_batch_keyboard(batch, {11: trash})
    btn = _contact_buttons(kb)[0]
    assert btn.style == "danger"  # 📇 text, but colour still status-driven
    assert btn.text == _CARD_INDEX_ICON


def test_called_once_ad_renders_card_icon_not_badge() -> None:
    # An ad lead no longer in fresh_ad_ids (called at least once) renders as a
    # normal DB contact: 📇, no custom emoji.
    batch = [11]
    states = {11: ContactState()}
    kb = build_batch_keyboard(batch, states, fresh_ad_ids=frozenset())
    btn = _contact_buttons(kb)[0]
    assert btn.text == _CARD_INDEX_ICON
    assert btn.icon_custom_emoji_id is None


def _all_callback_data(kb: InlineKeyboardMarkup) -> list[str]:
    return [
        b.callback_data for row in kb.inline_keyboard for b in row if b.callback_data
    ]


def test_single_next_batch_button_present_when_populated() -> None:
    _text, kb = build_batch_content([11], {11: ContactState()}, webapp_url="http://x")
    cds = _all_callback_data(kb)
    assert sum("next_batch" in c for c in cds) == 1
    assert all("refresh_batch" not in c for c in cds)
    assert all("new_batch" not in c for c in cds)


def test_single_next_batch_button_present_when_empty() -> None:
    _text, kb = build_batch_content([], {})
    cds = _all_callback_data(kb)
    assert any("next_batch" in c for c in cds)
    assert all("refresh_batch" not in c for c in cds)


def test_must_process_all_first_is_bilingual() -> None:
    _lang_var.set("uz")
    assert "qayta" in BatchListTemplates.must_process_all_first().lower()
    _lang_var.set("ru")
    assert "обработ" in BatchListTemplates.must_process_all_first().lower()
