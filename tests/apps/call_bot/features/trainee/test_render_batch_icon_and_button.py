"""Render: base contacts show position numbers; fresh ad leads show 📣 (plain)."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.call_bot.features.trainee.render_batch import (
    build_batch_content,
    build_batch_keyboard,
)
from apps.call_bot.features.trainee.templates import BatchListTemplates
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import CallResult, Disposition
from libs.core.i18n import _lang_var
from libs.templates.channel_icons import TELEGRAM_ICON


def _all_buttons(kb: InlineKeyboardMarkup) -> list[InlineKeyboardButton]:
    return [b for row in kb.inline_keyboard for b in row]


def _contact_buttons(kb: InlineKeyboardMarkup) -> list[InlineKeyboardButton]:
    return [
        b for b in _all_buttons(kb) if b.callback_data and "contact" in b.callback_data
    ]


def test_base_contacts_show_position_numbers() -> None:
    kb = build_batch_keyboard([11, 12, 13], {})
    btns = _contact_buttons(kb)
    assert [b.text for b in btns] == ["1", "2", "3"]
    assert all(b.icon_custom_emoji_id is None for b in btns)


def test_ad_leads_are_contiguous_prefix_then_numbers() -> None:
    # 2 ad leads + 3 base → [📣][📣][3][4][5]
    kb = build_batch_keyboard([1, 2, 3, 4, 5], {}, fresh_ad_ids=frozenset({1, 2}))
    texts = [b.text for b in _contact_buttons(kb)]
    assert texts == [TELEGRAM_ICON, TELEGRAM_ICON, "3", "4", "5"]


def test_ad_badge_is_plain_text_not_custom_emoji() -> None:
    kb = build_batch_keyboard([1], {}, fresh_ad_ids=frozenset({1}))
    btn = _contact_buttons(kb)[0]
    assert btn.text == TELEGRAM_ICON
    assert btn.icon_custom_emoji_id is None


def test_colour_precedence_unchanged() -> None:
    batch = [11]
    trash = ContactState(
        disposition=Disposition.WRONG_NUMBER, result=CallResult.NOANSWER
    )
    kb = build_batch_keyboard(batch, {11: trash})
    btn = _contact_buttons(kb)[0]
    assert btn.style == "danger"  # number text, but colour still status-driven
    assert btn.text == "1"


def test_called_once_ad_renders_number_not_badge() -> None:
    # An ad lead no longer in fresh_ad_ids (recomputed out on a rebuild) renders
    # as a normal numbered DB contact: position number, no badge.
    kb = build_batch_keyboard([11], {}, fresh_ad_ids=frozenset())
    btn = _contact_buttons(kb)[0]
    assert btn.text == "1"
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


# ---------- Part C (smart-normalizer): red 🔄 until the batch is done ----------


def _next_batch_btn(kb: InlineKeyboardMarkup) -> InlineKeyboardButton:
    return next(
        b
        for b in _all_buttons(kb)
        if b.callback_data and "next_batch" in b.callback_data
    )


def test_next_batch_red_when_unprocessed_in_batch() -> None:
    kb = build_batch_keyboard([11, 12], {11: ContactState()})  # 11 has no итог
    assert _next_batch_btn(kb).style == "danger"


def test_next_batch_red_on_mixed_batch() -> None:
    # Mutation guard: any() vs all() — ONE unprocessed contact among done
    # ones must already turn the button red.
    done = ContactState(disposition=Disposition.WRONG_NUMBER)
    kb = build_batch_keyboard([11, 12], {11: done, 12: ContactState()})
    assert _next_batch_btn(kb).style == "danger"


def test_next_batch_blue_when_all_processed() -> None:
    done = ContactState(disposition=Disposition.WRONG_NUMBER)
    kb = build_batch_keyboard([11], {11: done})
    assert _next_batch_btn(kb).style == "primary"


def test_next_batch_red_when_locked_regardless() -> None:
    done = ContactState(disposition=Disposition.WRONG_NUMBER)
    kb = build_batch_keyboard([11], {11: done}, locked=True)
    assert _next_batch_btn(kb).style == "danger"


def test_next_batch_blue_on_empty_batch() -> None:
    _text, kb = build_batch_content([], {})
    assert _next_batch_btn(kb).style == "primary"


def test_next_batch_blue_short_batch_all_processed() -> None:
    done = ContactState(disposition=Disposition.WRONG_NUMBER)
    kb = build_batch_keyboard([11, 12, 13], dict.fromkeys((11, 12, 13), done))
    assert _next_batch_btn(kb).style == "primary"
