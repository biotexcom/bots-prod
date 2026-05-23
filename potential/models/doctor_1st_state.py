"""Doctor1stState — frozen dataclass for the 🥼 Doctor 1st entity (Phase S36)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from potential.models.enums import TrackBStageKind


@dataclass(frozen=True, slots=True)
class Doctor1stState:
    kind: TrackBStageKind = TrackBStageKind.EMPTY
    scheduled_date: date | None = None
    scheduled_event_id: int | None = None
    closed_at: date | None = None
    verdict: str | None = None  # "ok" | "treatment_needed" | "rejected"
    full_ru: str = ""
    full_uz: str = ""
    prev_close_reason: str | None = None
