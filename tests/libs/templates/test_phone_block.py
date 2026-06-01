"""Unit tests for the shared phone-block formatter (Group A)."""

from __future__ import annotations

from datetime import UTC, datetime

from libs.models.contact_phone import ContactPhone
from libs.templates.phone_block import format_phone_block


def _phone(
    pid: int = 1,
    phone: str = "+998901234567",
    *,
    is_primary: bool = False,
    has_whatsapp: bool = False,
    has_telegram: bool = False,
    telegram_username: str | None = None,
) -> ContactPhone:
    return ContactPhone(
        id=pid,
        contact_id=1,
        phone=phone,
        country_code="UZ",
        is_primary=is_primary,
        has_whatsapp=has_whatsapp,
        has_telegram=has_telegram,
        telegram_username=telegram_username,
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
    )


def test_empty_list_returns_empty_string() -> None:
    assert format_phone_block([]) == ""


def test_primary_marker_only() -> None:
    out = format_phone_block([_phone(is_primary=True)])
    assert out == "📞+998901234567⭐"


def test_whatsapp_link_uses_digits_only() -> None:
    out = format_phone_block([_phone(phone="+998901234567", has_whatsapp=True)])
    assert '<a href="https://wa.me/998901234567">💬</a>' in out
    assert "wa.me/+" not in out


def test_telegram_username_on_own_line_below_number() -> None:
    out = format_phone_block(
        [_phone(is_primary=True, has_telegram=True, telegram_username="masha")]
    )
    lines = out.split("\n")
    # Number line keeps the 📱 icon (clickable); @username sits on its own
    # indented line below, as before.
    assert lines[0] == '📞+998901234567⭐<a href="https://t.me/masha">📱</a>'
    assert lines[1] == '   <a href="https://t.me/masha">@masha</a>'


def test_primary_telegram_whatsapp_combined() -> None:
    # Primary + Telegram(username) + WhatsApp: number row shows ⭐💬📱 (no
    # spaces), @username on its own line below.
    out = format_phone_block(
        [
            _phone(
                is_primary=True,
                has_whatsapp=True,
                has_telegram=True,
                telegram_username="masha",
            )
        ]
    )
    lines = out.split("\n")
    assert lines[0] == (
        "📞+998901234567⭐"
        '<a href="https://wa.me/998901234567">💬</a>'
        '<a href="https://t.me/masha">📱</a>'
    )
    assert lines[1] == '   <a href="https://t.me/masha">@masha</a>'


def test_telegram_no_username_uses_tme_plus_digits() -> None:
    out = format_phone_block([_phone(phone="998901234567", has_telegram=True)])
    assert '<a href="https://t.me/+998901234567">📱</a>' in out


def test_marker_order_star_whatsapp_telegram() -> None:
    out = format_phone_block(
        [
            _phone(
                is_primary=True,
                has_whatsapp=True,
                has_telegram=True,
                telegram_username="masha",
            )
        ]
    )
    star = out.index("⭐")
    wa = out.index("wa.me")
    tg = out.index("t.me")
    assert star < wa < tg


def test_star_independent_of_messenger_flags() -> None:
    # Primary with NO messenger flags still shows ⭐.
    out = format_phone_block([_phone(is_primary=True)])
    assert "⭐" in out
    assert "wa.me" not in out
    assert "t.me" not in out


def test_primary_sorted_first_continuation_has_no_phone_emoji() -> None:
    phones = [
        _phone(pid=1, phone="998900000001"),
        _phone(pid=2, phone="998900000002", is_primary=True),
    ]
    out = format_phone_block(phones)
    lines = out.split("\n")
    assert lines[0] == "📞998900000002⭐"
    assert lines[1] == "   998900000001"
    assert "📞" not in lines[1]


def test_no_primary_first_phone_is_anchor() -> None:
    phones = [_phone(pid=1, phone="998900000001"), _phone(pid=2, phone="998900000002")]
    out = format_phone_block(phones)
    lines = out.split("\n")
    assert lines[0] == "📞998900000001"
    assert lines[1] == "   998900000002"
    assert "⭐" not in out


def test_strips_leading_at_from_username() -> None:
    out = format_phone_block(
        [_phone(has_telegram=True, telegram_username="@masha")]
    )
    assert "@@" not in out
    assert '<a href="https://t.me/masha">@masha</a>' in out


def test_html_escapes_username_and_phone() -> None:
    out = format_phone_block(
        [_phone(phone="<b>998</b>", has_telegram=True, telegram_username="<i>x</i>")]
    )
    assert "<b>998</b>" not in out
    assert "&lt;b&gt;998&lt;/b&gt;" in out
    assert "<i>x</i>" not in out
    assert "&lt;i&gt;x&lt;/i&gt;" in out


def test_format_agnostic_displays_phone_as_is() -> None:
    # Stored WITHOUT leading '+' → displayed without '+', link still digits-only.
    out = format_phone_block([_phone(phone="998901234567", has_whatsapp=True)])
    assert "📞998901234567" in out
    assert "wa.me/998901234567" in out
