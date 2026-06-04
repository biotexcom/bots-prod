"""The Telegram ad channel — pool column that exists today (W1 ships no migration)."""

from __future__ import annotations

from libs.ad_intake import Channel
from libs.common.ad_sources import TELEGRAM_AD
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID

TELEGRAM_CHANNEL = Channel(
    source=TELEGRAM_AD,
    pool_flag_column="receives_ad_leads",
    icon_emoji_id=TELEGRAM_EMOJI_ID,
)
