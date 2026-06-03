from __future__ import annotations

from datetime import datetime

from call_bot.models.contact_phone import ContactPhone
from potential.features.potential_pipeline.render.formatting import _format_phone_row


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


class TestListFormattingMarkers:
    def test_whatsapp_uses_custom_emoji(self) -> None:
        p = _phone(has_whatsapp=True)
        lines = _format_phone_row(p, 1, show_star=True)
        assert any("tg-emoji" in line for line in lines)

    def test_telegram_uses_custom_emoji(self) -> None:
        p = _phone(has_telegram=True)
        lines = _format_phone_row(p, 1, show_star=True)
        assert any("tg-emoji" in line for line in lines)
