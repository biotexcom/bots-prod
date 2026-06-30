"""Fresh ad leads render the plain 📣 badge (persists per list); base = number."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.call_bot.features.trainee.render_batch import build_batch_keyboard
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import CallResult
from libs.templates.channel_icons import TELEGRAM_ICON


def _flatten(kb: InlineKeyboardMarkup) -> list[InlineKeyboardButton]:
    return [b for row in kb.inline_keyboard for b in row]


def test_fresh_ad_gets_plain_badge_base_gets_number() -> None:
    kb = build_batch_keyboard([101, 102], {}, fresh_ad_ids=frozenset({101}))
    contacts = [b for b in _flatten(kb) if "contact" in (b.callback_data or "")]
    ad_btn = next(b for b in contacts if "101" in (b.callback_data or ""))
    plain_btn = next(b for b in contacts if "102" in (b.callback_data or ""))

    assert ad_btn.text == TELEGRAM_ICON  # plain unicode badge
    assert ad_btn.icon_custom_emoji_id is None
    assert plain_btn.text == "2"  # base contact shows its 1-based position


def test_called_fresh_ad_keeps_badge() -> None:
    # Called (ANSWER) but no итог yet → badge stays (it persists per list anyway).
    states = {101: ContactState(result=CallResult.ANSWER)}
    kb = build_batch_keyboard([101], states, fresh_ad_ids=frozenset({101}))
    btn = next(b for b in _flatten(kb) if "contact" in (b.callback_data or ""))
    assert btn.text == TELEGRAM_ICON
    assert btn.icon_custom_emoji_id is None


def test_processed_fresh_ad_keeps_badge_until_rebuild() -> None:
    # An итог is chosen but the same list is on screen → badge PERSISTS (Part D);
    # it reverts to a number only when 🔄 Новый список rebuilds the list.
    states = {101: ContactState(result=CallResult.ANSWER, disposition="wants_program")}
    kb = build_batch_keyboard([101], states, fresh_ad_ids=frozenset({101}))
    btn = next(b for b in _flatten(kb) if "contact" in (b.callback_data or ""))
    assert btn.text == TELEGRAM_ICON  # still the badge
    assert btn.icon_custom_emoji_id is None  # plain unicode now
