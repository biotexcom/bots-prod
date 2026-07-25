"""Doctor2ndState — frozen dataclass for the 🥼🥼 Doctor 2nd entity (Phase S36)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from apps.potential.models.enums import TrackBStageKind


@dataclass(frozen=True, slots=True)
class Doctor2ndState:
    kind: TrackBStageKind = TrackBStageKind.EMPTY
    scheduled_date: date | None = None
    scheduled_event_id: int | None = None
    closed_at: date | None = None
    verdict: str | None = None  # "ok" | "rejected"
    donor_verdict_at: date | None = None
    donor_full_ru: str = ""
    donor_full_uz: str = ""
    extension_count: int = 0
    # reschedule reason while ACTIVE (rejection reason lives in donor_full_*)
    full_ru: str = ""
    full_uz: str = ""
    closed_event_id: int = 0
    # ф4: the conveyor blue «ждём заключение» wait (SENT_TO_DOCTOR fold branch).
    sent_on: date | None = None
    awaiting_conclusion: bool = False
    send_id: int | None = None
    # fix-4 F2-59 §2/§3 — the doctor-1 twin's field, same contract.
    composed_ru: str = ""
    composed_uz: str = ""
