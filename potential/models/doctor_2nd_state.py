"""Doctor2ndState — frozen dataclass for the 🥼🥼 Doctor 2nd entity (Phase S36)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from potential.models.enums import TrackBStageKind


@dataclass(frozen=True, slots=True)
class Doctor2ndState:
    kind: TrackBStageKind = TrackBStageKind.EMPTY
    scheduled_date: date | None = None
    scheduled_event_id: int | None = None
    closed_at: date | None = None
    verdict: str | None = None  # "ok" | "rejected"
    donor_verdict_at: date | None = None
    donor_short_ru: str = ""
    donor_short_uz: str = ""
    donor_full_ru: str = ""
    donor_full_uz: str = ""
