"""Single source of truth for channel→icon: Telegram = 📣, WhatsApp = 💬.

One icon per channel, used for BOTH meanings — "lead came from this channel's
ad" (обзвон badge) and "number is reachable on this channel" (card phone marks).
Replaces the premium custom-emoji ids in libs/telegram/custom_emoji.py (deleted)
with plain unicode that renders identically for everyone.
"""

from __future__ import annotations

TELEGRAM_ICON: str = "📣"
WHATSAPP_ICON: str = "💬"
