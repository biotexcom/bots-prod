"""The Telegram ad channel — pool column that exists today (W1 ships no migration)."""

from __future__ import annotations

from libs.ad_intake import Channel
from libs.core.ad_sources import TELEGRAM_AD
from libs.templates.channel_icons import TELEGRAM_ICON

TELEGRAM_CHANNEL = Channel(
    source=TELEGRAM_AD,
    pool_flag_column="receives_ad_leads",
    icon=TELEGRAM_ICON,
)
