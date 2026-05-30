"""Single extensible registry of contact origins that count as an "ad lead".

"Is this an ad lead?" is ALWAYS ``is_ad_source(contact.source)`` — never a
scattered ``== 'telegram_ad'``. A future ad channel = add one string to
``AD_SOURCES``; the badge/priority logic (AD3) keys off this set, so it
generalises for free. ``source`` itself stays free-text (the raw origin
label); ``AD_SOURCES`` is the curated subset that counts as "ad".
"""

from __future__ import annotations

TELEGRAM_AD = "telegram_ad"

AD_SOURCES: frozenset[str] = frozenset({TELEGRAM_AD})


def is_ad_source(source: str | None) -> bool:
    """True when ``source`` is one of the curated ad origins."""
    return source in AD_SOURCES
