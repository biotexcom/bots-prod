"""Phase S11 — name shortening per spec §1.3 (PM-S11-7).

One whitespace-separated word → as-is. Two+ → first word + initials of the rest.
Hyphens (`Дилнора-Гульнара`) and apostrophes (`O'tkir`) count as part of a word.
Empty / whitespace-only → bilingual fallback.
"""

from __future__ import annotations

from libs.i18n import _t


def shorten_name(raw: str | None) -> str:
    if not raw:
        return _t(ru="без имени", uz="ismsiz")
    parts = raw.strip().split()
    if not parts:
        return _t(ru="без имени", uz="ismsiz")
    if len(parts) == 1:
        return parts[0]
    initials = " ".join(f"{p[0]}." for p in parts[1:] if p)
    return f"{parts[0]} {initials}"
