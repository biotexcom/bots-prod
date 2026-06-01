"""Shared phone-block formatter for contact cards (Обзвон + Потенциальные).

One multi-line block. Format-agnostic on the stored phone string (some rows
hold "+998…", some "998…"; CSV imports may lack the "+"). Display text is the
phone AS-IS (HTML-escaped); link hrefs are built from digits-only.

Per-line shape (icons inline, in this order):
    📞{phone}{markers}   ← anchor line (primary first, else the first phone)
       {phone}{markers}   ← continuation lines (3-space indent, no 📞)

markers = ⭐(if primary) 💬(wa.me link, if has_whatsapp) Telegram-part(if
has_telegram): @{username} as a t.me link when telegram_username is set, else
📱 t.me/+digits link.

Plain emoji inside <a href> (NOT custom <tg-emoji> — it cannot nest in <a>).
Both cards render with parse_mode="HTML" (global DefaultBotProperties); the
phone text and username are HTML-escaped at this boundary.
"""

from __future__ import annotations

import html as _html
import re

from libs.models.contact_phone import ContactPhone

_NON_DIGIT = re.compile(r"\D")


def _digits(phone: str) -> str:
    return _NON_DIGIT.sub("", phone)


def _markers(phone: ContactPhone) -> str:
    parts: list[str] = []
    if phone.is_primary:
        parts.append("⭐")
    digits = _digits(phone.phone)
    if phone.has_whatsapp:
        parts.append(f'<a href="https://wa.me/{digits}">💬</a>')
    if phone.has_telegram:
        username = (phone.telegram_username or "").lstrip("@")
        if username:
            safe = _html.escape(username)
            parts.append(f'<a href="https://t.me/{safe}">@{safe}</a>')
        else:
            parts.append(f'<a href="https://t.me/+{digits}">📱</a>')
    return "".join(parts)


def _line(phone: ContactPhone, *, anchor: bool) -> str:
    prefix = "📞" if anchor else "   "
    return f"{prefix}{_html.escape(phone.phone)}{_markers(phone)}"


def format_phone_block(phones: list[ContactPhone]) -> str:
    """Build the card phone block, or "" when there are no phones."""
    if not phones:
        return ""
    primary = next((p for p in phones if p.is_primary), None)
    if primary is not None:
        ordered = [primary, *(p for p in phones if p is not primary)]
    else:
        ordered = list(phones)
    return "\n".join(
        _line(p, anchor=(i == 0)) for i, p in enumerate(ordered)
    )
