"""Single registry of every potential-domain action icon (design §4.4).

ONE source so the active-stage icon can never be defined twice differently.
Обзвон (call_bot) is a SEPARATE domain with its own non-overlapping icons and
is NOT part of this registry (monorepo forbids call_bot↔potential imports).
"""

from __future__ import annotations

from enum import Enum


class ActionIcon(Enum):
    PERIOD = "🌙"
    COKE = "💊"
    ANALYSES = "🧪"
    DOCTOR_1ST = "🥼"
    TREATMENT = "🤒"
    DOCTOR_2ND = "🥼🥼"
    OTHER = "🔖"
    DIF = "💉"
    FLIGHT = "✈️"
