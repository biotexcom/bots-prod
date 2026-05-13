from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class TrackLine:
    sort_date: date
    text: str
    full_ru: str = ""
    full_uz: str = ""


def status_circle(expected: date, today: date) -> str:
    return "🟡" if expected >= today else "🟠"
