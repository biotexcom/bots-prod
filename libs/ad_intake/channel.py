"""Channel descriptor — the per-source knobs the shared intake core needs.

A ``Channel`` is a CALL-SITE argument to ``IntakeService.submit`` (never a DI
singleton), so one shared service instance serves every channel. ``has_ad`` is
NOT a channel field — it is a per-submit signal (umbrella §5).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Channel:
    source: str  # "telegram_ad" | "whatsapp" — written to contacts.source
    pool_flag_column: str  # managers boolean column gating the round-robin pool
    icon: str  # plain-unicode channel badge (e.g. 📣 / 💬) — used by the fresh-lead badge
