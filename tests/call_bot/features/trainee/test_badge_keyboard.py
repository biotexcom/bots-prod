"""Fresh ad leads render the 📱 custom-emoji badge; every other contact shows 📇."""

from call_bot.features.trainee.render_batch import build_batch_keyboard
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID

_CARD_INDEX_ICON = "\U0001f4c7"  # 📇


def _flatten(kb):  # type: ignore[no-untyped-def]
    return [b for row in kb.inline_keyboard for b in row]


def test_fresh_ad_gets_custom_emoji_no_number() -> None:
    kb = build_batch_keyboard(
        [101, 102], {}, all_processed=False, fresh_ad_ids=frozenset({101})
    )
    contacts = [b for b in _flatten(kb) if "contact" in (b.callback_data or "")]
    ad_btn = next(b for b in contacts if "101" in b.callback_data)
    plain_btn = next(b for b in contacts if "102" in b.callback_data)

    assert ad_btn.icon_custom_emoji_id == TELEGRAM_EMOJI_ID
    assert ad_btn.text == " "  # only the custom-emoji icon shows; no text glyph
    assert "📱" not in ad_btn.text
    assert plain_btn.text == _CARD_INDEX_ICON  # non-fresh contacts show 📇


def test_called_fresh_ad_keeps_badge_until_disposition() -> None:
    # Called (ANSWER) but no итог yet → still NOT processed → badge stays.
    states = {101: ContactState(result=CallResult.ANSWER)}
    kb = build_batch_keyboard(
        [101], states, all_processed=False, fresh_ad_ids=frozenset({101})
    )
    btn = next(b for b in _flatten(kb) if "contact" in (b.callback_data or ""))
    assert btn.icon_custom_emoji_id == TELEGRAM_EMOJI_ID
    assert btn.text == " "


def test_processed_fresh_ad_reverts_to_card_icon() -> None:
    # Once an итог is set the fresh-ad badge gives way to the 📇 card icon.
    states = {101: ContactState(result=CallResult.ANSWER, disposition="wants_program")}
    kb = build_batch_keyboard(
        [101], states, all_processed=False, fresh_ad_ids=frozenset({101})
    )
    btn = next(b for b in _flatten(kb) if "contact" in (b.callback_data or ""))
    assert btn.icon_custom_emoji_id is None
    assert btn.text == _CARD_INDEX_ICON
