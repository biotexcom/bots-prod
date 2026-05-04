"""Phase S14 §7.6 — phone block formatter for main-card header.

Pure helper. Multi-line output:

    📞{primary_phone}{⭐}{💬 if WhatsApp}{📱 if Telegram}
       @{telegram_username}                ← only when supplied
       +{additional_phone}{markers}        ← repeats for each non-primary

HTML-escape applied at the embedding boundary (the main card uses
`parse_mode="HTML"`). Phone numbers are digits-only by Pydantic validator
upstream; escaping costs nothing on digit strings and stays defensive.
"""

from __future__ import annotations

import html as _html

from call_bot.models.contact_phone import ContactPhone


def _markers(phone: ContactPhone) -> str:
    """Return concatenated marker glyphs `⭐💬📱` per design-doc §7.6 order."""
    parts: list[str] = []
    if phone.is_primary:
        parts.append("⭐")
    if phone.has_whatsapp:
        parts.append("💬")
    if phone.has_telegram:
        parts.append("📱")
    return "".join(parts)


def format_phones_block(
    phones: list[ContactPhone],
    telegram_username: str | None,
) -> str:
    """Build the main-card phone block, or "" when no phones."""
    if not phones:
        return ""
    # Sort primary first; preserve original order otherwise.
    primary = next((p for p in phones if p.is_primary), None)
    rest: list[ContactPhone] = [p for p in phones if p is not primary]
    lines: list[str] = []
    if primary is not None:
        lines.append(f"📞{_html.escape(primary.phone)}{_markers(primary)}")
    if telegram_username:
        username = telegram_username.lstrip("@")
        lines.append(f"   @{_html.escape(username)}")
    if primary is None:
        # No primary marker → still surface the first phone as anchor.
        first = rest[0]
        rest = rest[1:]
        lines.append(f"📞{_html.escape(first.phone)}{_markers(first)}")
    for p in rest:
        lines.append(f"   {_html.escape(p.phone)}{_markers(p)}")
    return "\n".join(lines)
