"""Shared phone-block formatter for contact cards (Обзвон + Потенциальные).

One multi-line block. Format-agnostic on the stored phone string (some rows
hold "+998…", some "998…"; CSV imports may lack the "+"). Display text always
carries a leading "+" (E.164): the stored string is shown HTML-escaped with a
"+" prepended only when absent, so Telegram auto-links the number (Copy phone /
Add contact) identically on both cards regardless of how the row was stored.
Storage stays digit-only by contract (see libs/core/phone.normalize_phone) —
this is a DISPLAY-only normalization and never touches the digit-only lookup /
dedup paths. Link hrefs are built from digits-only (except the username-based
t.me link, which uses the username).

Per-line shape:
    📞{phone}{markers}        ← anchor line (primary first, else the first phone)
       @{username}            ← own line, only when the phone has a Telegram username
       {phone}{markers}        ← continuation phones (3-space indent, no 📞)
       @{username}

markers (concatenated, NO spaces, in this order):
    ⭐ (if primary) 💬 (wa.me link, if has_whatsapp) 📣 (t.me link, if has_telegram)

The 📣 icon stays on the number line whenever the phone has Telegram. When the
phone also has a username, the `@username` is shown on its OWN indented line
below (both the 📣 and the @username link to the same Telegram target). Both
markers are clickable plain emoji inside <a href> (custom <tg-emoji> cannot nest
in a link). Both cards render with parse_mode="HTML" (global
DefaultBotProperties); the phone text and username are HTML-escaped here.
"""

from __future__ import annotations

import html as _html
import re

from libs.models.contact_phone import ContactPhone
from libs.templates.channel_icons import TELEGRAM_ICON, WHATSAPP_ICON

_NON_DIGIT = re.compile(r"\D")


def _digits(phone: str) -> str:
    return _NON_DIGIT.sub("", phone)


def _display(phone: str) -> str:
    """The phone as shown: guarantee a leading '+' (E.164) for Telegram linking.

    Prepends '+' only when absent — never strips digits — so already-'+998…'
    rows and rare non-UZ '+7…' rows pass through unchanged while bare '998…'
    rows gain the '+' that makes Telegram render the Copy-phone menu.
    """
    return phone if phone.startswith("+") else f"+{phone}"


def _username(phone: ContactPhone) -> str:
    """The phone's Telegram username, leading '@' stripped, or "" when absent."""
    if not phone.has_telegram:
        return ""
    return (phone.telegram_username or "").lstrip("@")


def _telegram_href(phone: ContactPhone) -> str:
    """t.me link for the phone: by username when set, else by digits."""
    username = _username(phone)
    if username:
        return f"https://t.me/{_html.escape(username)}"
    return f"https://t.me/+{_digits(phone.phone)}"


def format_phone_markers(phone: ContactPhone, *, show_star: bool = True) -> str:
    """Clickable channel markers for one phone: ⭐ (primary) 💬 (wa.me) 📣 (t.me).

    Shared by both cards. The emoji literals come from libs/templates/channel_icons
    (no inline literal). Custom <tg-emoji> cannot nest in <a href>, so the marks
    are plain unicode inside the link. `show_star` lets a caller suppress the ⭐
    (the list uses it conditionally on has_uz_phone).
    """
    parts: list[str] = []
    if phone.is_primary and show_star:
        parts.append("⭐")
    if phone.has_whatsapp:
        parts.append(
            f'<a href="https://wa.me/{_digits(phone.phone)}">{WHATSAPP_ICON}</a>'
        )
    if phone.has_telegram:
        parts.append(f'<a href="{_telegram_href(phone)}">{TELEGRAM_ICON}</a>')
    return "".join(parts)


def _phone_lines(phone: ContactPhone, *, anchor: bool) -> list[str]:
    prefix = "📞" if anchor else "   "
    number = _html.escape(_display(phone.phone))
    lines = [f"{prefix}{number}{format_phone_markers(phone)}"]
    username = _username(phone)
    if username:
        safe = _html.escape(username)
        lines.append(f'   <a href="https://t.me/{safe}">@{safe}</a>')
    return lines


def format_phone_block(phones: list[ContactPhone]) -> str:
    """Build the card phone block, or "" when there are no phones."""
    if not phones:
        return ""
    primary = next((p for p in phones if p.is_primary), None)
    if primary is not None:
        ordered = [primary, *(p for p in phones if p is not primary)]
    else:
        ordered = list(phones)
    lines: list[str] = []
    for i, phone in enumerate(ordered):
        lines.extend(_phone_lines(phone, anchor=(i == 0)))
    return "\n".join(lines)
