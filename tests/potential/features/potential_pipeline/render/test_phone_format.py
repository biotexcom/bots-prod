"""Phase S14 §7.6 — phone-block formatter for main-card header.

Pure function. Input:
  - list[ContactPhone] (primary first if any, then additional)
  - telegram_username: str | None — typically lifted from primary phone

Output: multi-line string per design-doc §7.6:

    📞+998901234567⭐💬📱             ← primary, no leading indent
       @masha_ivanova                  ← TG username, 3-space indent
       +998912345678💬                 ← additional phones, 3-space indent

Empty string when phones list is empty. HTML-escape any user data inside
the phone strings (we set HTML parse_mode on the main card).
"""

from __future__ import annotations

from datetime import UTC, datetime

from call_bot.models.contact_phone import ContactPhone
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID, WHATSAPP_EMOJI_ID
from potential.features.potential_pipeline.render.phone_format import (
    format_phones_block,
)


def _phone(
    phone_id: int,
    phone: str,
    *,
    is_primary: bool = False,
    has_whatsapp: bool = False,
    has_telegram: bool = False,
    telegram_username: str | None = None,
) -> ContactPhone:
    return ContactPhone(
        id=phone_id,
        contact_id=1,
        phone=phone,
        country_code="UZ",
        is_primary=is_primary,
        has_telegram=has_telegram,
        telegram_username=telegram_username,
        has_whatsapp=has_whatsapp,
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
    )


def test_primary_with_all_markers() -> None:
    phones = [
        _phone(
            1,
            "+998901234567",
            is_primary=True,
            has_whatsapp=True,
            has_telegram=True,
        )
    ]
    out = format_phones_block(phones, telegram_username=None)
    assert "📞+998901234567⭐" in out
    assert f'emoji-id="{WHATSAPP_EMOJI_ID}"' in out
    assert f'emoji-id="{TELEGRAM_EMOJI_ID}"' in out


def test_primary_plus_tg_username_plus_extra_phone() -> None:
    phones = [
        _phone(
            1,
            "+998901234567",
            is_primary=True,
            has_whatsapp=True,
            has_telegram=True,
        ),
        _phone(2, "+998912345678", has_whatsapp=True, has_telegram=False),
    ]
    out = format_phones_block(phones, telegram_username="masha_ivanova")
    assert "📞+998901234567⭐" in out
    assert "tg-emoji" in out
    assert "   @masha_ivanova" in out
    assert "   +998912345678" in out


def test_no_phones_returns_empty_string() -> None:
    assert format_phones_block([], telegram_username=None) == ""


def test_username_without_at_prefix_added() -> None:
    phones = [_phone(1, "+998901234567", is_primary=True, has_telegram=True)]
    out = format_phones_block(phones, telegram_username="some_user")
    assert "@some_user" in out


def test_username_with_at_prefix_kept_single() -> None:
    phones = [_phone(1, "+998901234567", is_primary=True, has_telegram=True)]
    out = format_phones_block(phones, telegram_username="@some_user")
    # We do NOT want "@@some_user" — strip leading @ before re-adding.
    assert "@@" not in out
    assert "@some_user" in out


def test_no_primary_marker_on_non_primary() -> None:
    # Edge case: no primary phone (data-quality issue but defensible).
    phones = [_phone(1, "+998901234567")]
    out = format_phones_block(phones, telegram_username=None)
    assert "⭐" not in out
    assert "+998901234567" in out


def test_html_escapes_telegram_username() -> None:
    # Trainee-supplied data could contain HTML metachars; main-card uses
    # parse_mode=HTML so we must escape at this boundary.
    phones = [_phone(1, "+998901234567", is_primary=True, has_telegram=True)]
    out = format_phones_block(phones, telegram_username="<malicious>")
    assert "<malicious>" not in out
    assert "&lt;malicious&gt;" in out
