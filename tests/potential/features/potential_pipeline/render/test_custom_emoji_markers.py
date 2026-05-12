from __future__ import annotations

from datetime import datetime

from call_bot.models.contact_phone import ContactPhone
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID, WHATSAPP_EMOJI_ID
from potential.features.potential_pipeline.render.formatting import _format_phone_row
from potential.features.potential_pipeline.render.phone_format import (
    _markers,
)


def _phone(
    *,
    is_primary: bool = False,
    has_whatsapp: bool = False,
    has_telegram: bool = False,
) -> ContactPhone:
    return ContactPhone(
        id=1,
        contact_id=1,
        phone="+79001234567",
        country_code="RU",
        is_primary=is_primary,
        has_whatsapp=has_whatsapp,
        has_telegram=has_telegram,
        created_at=datetime(2026, 1, 1),
    )


class TestPhoneFormatMarkers:
    def test_whatsapp_marker_uses_custom_emoji(self) -> None:
        result = _markers(_phone(has_whatsapp=True))
        assert f'<tg-emoji emoji-id="{WHATSAPP_EMOJI_ID}">' in result
        assert "💬" in result

    def test_telegram_marker_uses_custom_emoji(self) -> None:
        result = _markers(_phone(has_telegram=True))
        assert f'<tg-emoji emoji-id="{TELEGRAM_EMOJI_ID}">' in result
        assert "📱" in result

    def test_primary_star_unchanged(self) -> None:
        result = _markers(_phone(is_primary=True))
        assert result == "⭐"

    def test_all_markers_combined(self) -> None:
        result = _markers(
            _phone(is_primary=True, has_whatsapp=True, has_telegram=True)
        )
        assert "⭐" in result
        assert "tg-emoji" in result


class TestListFormattingMarkers:
    def test_whatsapp_uses_custom_emoji(self) -> None:
        p = _phone(has_whatsapp=True)
        lines = _format_phone_row(p, 1)
        assert any("tg-emoji" in line for line in lines)

    def test_telegram_uses_custom_emoji(self) -> None:
        p = _phone(has_telegram=True)
        lines = _format_phone_row(p, 1)
        assert any("tg-emoji" in line for line in lines)
