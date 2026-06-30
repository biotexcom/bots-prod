"""Main-card phone markers reuse the shared phone_block renderer (plain 📣/💬)."""

from __future__ import annotations

from datetime import datetime

from apps.call_bot.models.contact_phone import ContactPhone
from apps.potential.features.potential_pipeline.render.formatting import (
    _format_phone_row,
)
from libs.templates.channel_icons import TELEGRAM_ICON, WHATSAPP_ICON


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
    def test_telegram_marker_plain_and_clickable(self) -> None:
        out = "\n".join(_format_phone_row(_phone(has_telegram=True), 1, show_star=True))
        assert TELEGRAM_ICON in out and "<tg-emoji" not in out and "t.me/" in out

    def test_whatsapp_marker_plain_and_clickable(self) -> None:
        out = "\n".join(_format_phone_row(_phone(has_whatsapp=True), 1, show_star=True))
        assert WHATSAPP_ICON in out and "wa.me/" in out
