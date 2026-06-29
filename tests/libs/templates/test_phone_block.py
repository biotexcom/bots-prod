"""Unit tests for the shared phone-block formatter (Group A)."""

from __future__ import annotations

from datetime import UTC, datetime

from libs.models.contact_phone import ContactPhone
from libs.templates.channel_icons import TELEGRAM_ICON, WHATSAPP_ICON
from libs.templates.phone_block import format_phone_block, format_phone_markers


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
    # Number line keeps the 📣 icon (clickable); @username sits on its own
    # indented line below, as before.
    assert lines[0] == '📞+998901234567⭐<a href="https://t.me/masha">📣</a>'
    assert lines[1] == '   <a href="https://t.me/masha">@masha</a>'


def test_primary_telegram_whatsapp_combined() -> None:
    # Primary + Telegram(username) + WhatsApp: number row shows ⭐💬📣 (no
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
        '<a href="https://t.me/masha">📣</a>'
    )
    assert lines[1] == '   <a href="https://t.me/masha">@masha</a>'


def test_telegram_no_username_uses_tme_plus_digits() -> None:
    out = format_phone_block([_phone(phone="998901234567", has_telegram=True)])
    assert '<a href="https://t.me/+998901234567">📣</a>' in out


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
    assert lines[0] == "📞+998900000002⭐"
    assert lines[1] == "   +998900000001"
    assert "📞" not in lines[1]


def test_no_primary_first_phone_is_anchor() -> None:
    phones = [_phone(pid=1, phone="998900000001"), _phone(pid=2, phone="998900000002")]
    out = format_phone_block(phones)
    lines = out.split("\n")
    assert lines[0] == "📞+998900000001"
    assert lines[1] == "   +998900000002"
    assert "⭐" not in out


def test_continuation_phone_keeps_markers_and_username_line() -> None:
    # A SECONDARY (continuation) phone must still render its markers on the
    # number line and its @username on the line below — the anchor flag only
    # swaps the 📞 prefix, never gates markers/username.
    phones = [
        _phone(pid=1, phone="998900000001", is_primary=True),
        _phone(
            pid=2,
            phone="998900000002",
            has_whatsapp=True,
            has_telegram=True,
            telegram_username="bob",
        ),
    ]
    out = format_phone_block(phones)
    lines = out.split("\n")
    assert lines[0] == "📞+998900000001⭐"
    assert lines[1] == (
        "   +998900000002"
        '<a href="https://wa.me/998900000002">💬</a>'
        '<a href="https://t.me/bob">📣</a>'
    )
    assert lines[2] == '   <a href="https://t.me/bob">@bob</a>'
    assert "📞" not in lines[1]


def test_both_messengers_no_username_single_line_no_at_line() -> None:
    # WhatsApp + Telegram but NO username: one number line with 💬 + 📣(digits
    # href), and NO @username line.
    out = format_phone_block(
        [_phone(phone="998901234567", has_whatsapp=True, has_telegram=True)]
    )
    lines = out.split("\n")
    assert len(lines) == 1
    assert lines[0] == (
        "📞+998901234567"
        '<a href="https://wa.me/998901234567">💬</a>'
        '<a href="https://t.me/+998901234567">📣</a>'
    )
    assert "@" not in out


def test_strips_leading_at_from_username() -> None:
    out = format_phone_block([_phone(has_telegram=True, telegram_username="@masha")])
    assert "@@" not in out
    assert '<a href="https://t.me/masha">@masha</a>' in out


def test_username_gated_on_has_telegram_not_on_username_presence() -> None:
    # has_telegram=False with a stored username is a contradictory data state:
    # the 📣 marker and the @username line are BOTH gated on has_telegram, never
    # on the username string. So nothing Telegram-related renders.
    out = format_phone_block(
        [_phone(is_primary=True, has_telegram=False, telegram_username="masha")]
    )
    assert out == "📞+998901234567⭐"
    assert "masha" not in out
    assert "t.me" not in out


def test_html_escapes_username_and_phone() -> None:
    out = format_phone_block(
        [_phone(phone="<b>998</b>", has_telegram=True, telegram_username="<i>x</i>")]
    )
    assert "<b>998</b>" not in out
    assert "&lt;b&gt;998&lt;/b&gt;" in out
    assert "<i>x</i>" not in out
    assert "&lt;i&gt;x&lt;/i&gt;" in out


def test_bare_phone_gets_plus_for_display() -> None:
    # Stored WITHOUT leading '+' → displayed WITH '+' (so Telegram auto-links it);
    # link href stays digits-only. This is the obzvon-vs-potential parity fix.
    out = format_phone_block([_phone(phone="998901234567", has_whatsapp=True)])
    assert "📞+998901234567" in out
    assert "wa.me/998901234567" in out
    assert "wa.me/+" not in out


def test_stored_plus_not_doubled() -> None:
    # Already-'+998…' rows pass through unchanged — no '++'.
    out = format_phone_block([_phone(phone="+998901234567", is_primary=True)])
    assert out == "📞+998901234567⭐"
    assert "++" not in out


def test_non_uz_plus_phone_preserved() -> None:
    # A rare non-UZ '+7…' row keeps its digits — '+' is prepended only when
    # absent, never by stripping-and-rebuilding, so foreign numbers survive.
    out = format_phone_block([_phone(phone="+79001234567")])
    assert "📞+79001234567" in out


def test_markers_stay_clickable_links_after_global_preview_off() -> None:
    # Disabling previews globally must NOT touch the wa.me/t.me anchors — the
    # 💬/📣 emoji remain clickable links; only the auto-preview plashka is gone.
    block = format_phone_block([_phone(phone="998901234567", has_whatsapp=True)])
    assert 'href="https://wa.me/998901234567"' in block
    assert "💬" in block


# --- format_phone_markers (the standalone shared marker renderer) ------------


def test_telegram_marker_is_megaphone_clickable() -> None:
    phone = _phone(has_telegram=True, telegram_username="alice")
    markers = format_phone_markers(phone)
    assert TELEGRAM_ICON in markers
    assert "<a href=" in markers and "t.me/alice" in markers  # still clickable


def test_whatsapp_marker_is_speech_clickable() -> None:
    phone = _phone(has_whatsapp=True)
    markers = format_phone_markers(phone)
    assert WHATSAPP_ICON in markers and "wa.me/" in markers


def test_show_star_false_omits_star() -> None:
    phone = _phone(is_primary=True)
    assert "⭐" not in format_phone_markers(phone, show_star=False)
