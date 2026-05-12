from __future__ import annotations

from libs.telegram.custom_emoji import (
    TELEGRAM_EMOJI_ID,
    WHATSAPP_EMOJI_ID,
    custom_emoji_tag,
)


class TestCustomEmojiTag:
    def test_whatsapp_tag(self) -> None:
        result = custom_emoji_tag(WHATSAPP_EMOJI_ID, "💬")
        assert result == '<tg-emoji emoji-id="5195189963045508732">💬</tg-emoji>'

    def test_telegram_tag(self) -> None:
        result = custom_emoji_tag(TELEGRAM_EMOJI_ID, "📱")
        assert result == '<tg-emoji emoji-id="5195402379243071510">📱</tg-emoji>'

    def test_constants_are_strings(self) -> None:
        assert isinstance(WHATSAPP_EMOJI_ID, str)
        assert isinstance(TELEGRAM_EMOJI_ID, str)
