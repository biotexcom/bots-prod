"""Render: DB contacts show 📇 (no numbers); single always-visible next_batch button."""

from call_bot.features.trainee.render_batch import build_batch_keyboard
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult, Disposition
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID

_CARD_INDEX_ICON = "\U0001f4c7"  # 📇


def _all_buttons(kb):
    return [b for row in kb.inline_keyboard for b in row]


def _contact_buttons(kb):
    return [
        b
        for b in _all_buttons(kb)
        if b.callback_data and "contact" in b.callback_data
    ]


def test_non_fresh_contacts_render_card_index_icon():
    batch = [11, 12]
    states = {11: ContactState(), 12: ContactState()}
    kb = build_batch_keyboard(batch, states, all_processed=False)
    contact_btns = _contact_buttons(kb)
    assert len(contact_btns) == 2
    assert all(b.text == _CARD_INDEX_ICON for b in contact_btns)  # 📇, no numbers


def test_fresh_ad_keeps_custom_emoji_no_index():
    batch = [11]
    states = {11: ContactState()}
    kb = build_batch_keyboard(
        batch, states, all_processed=False, fresh_ad_ids=frozenset({11})
    )
    btn = _contact_buttons(kb)[0]
    assert btn.icon_custom_emoji_id == TELEGRAM_EMOJI_ID
    assert btn.text == " "


def test_colour_precedence_unchanged():
    batch = [11]
    trash = ContactState(disposition=Disposition.WRONG_NUMBER, result=CallResult.NOANSWER)
    kb = build_batch_keyboard(batch, {11: trash}, all_processed=False)
    btn = _contact_buttons(kb)[0]
    assert btn.style == "danger"  # 📇 text, but colour still status-driven
    assert btn.text == _CARD_INDEX_ICON


def test_called_once_ad_renders_card_icon_not_badge():
    # An ad lead no longer in fresh_ad_ids (called at least once) renders as a
    # normal DB contact: 📇, no custom emoji.
    batch = [11]
    states = {11: ContactState()}
    kb = build_batch_keyboard(
        batch, states, all_processed=False, fresh_ad_ids=frozenset()
    )
    btn = _contact_buttons(kb)[0]
    assert btn.text == _CARD_INDEX_ICON
    assert btn.icon_custom_emoji_id is None
