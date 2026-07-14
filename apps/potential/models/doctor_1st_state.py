"""Doctor1stState — frozen dataclass for the 🥼 Doctor 1st entity (Phase S36)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from apps.potential.models.enums import TrackBStageKind


@dataclass(frozen=True, slots=True)
class Doctor1stState:
    kind: TrackBStageKind = TrackBStageKind.EMPTY
    scheduled_date: date | None = None
    scheduled_event_id: int | None = None
    closed_at: date | None = None
    verdict: str | None = None  # "ok" | "treatment_needed" | "rejected"
    extension_count: int = 0
    # ACTIVE = reschedule reason; CLOSED_NEGATIVE = rejection reason (never coexist)
    full_ru: str = ""
    full_uz: str = ""
    closed_event_id: int = 0
    # ф4: the conveyor blue «ждём заключение» wait (SENT_TO_DOCTOR fold branch).
    sent_on: date | None = None
    awaiting_conclusion: bool = False
    send_id: int | None = None
