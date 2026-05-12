from __future__ import annotations

WHATSAPP_EMOJI_ID: str = "5195189963045508732"
TELEGRAM_EMOJI_ID: str = "5195402379243071510"


def custom_emoji_tag(emoji_id: str, fallback: str) -> str:
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'
