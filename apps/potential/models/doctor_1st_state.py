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
    # F2-33 — see AnalysesState.reason_important.
    reason_important: bool = True
    full_uz: str = ""
    closed_event_id: int = 0
    # ф4: the conveyor blue «ждём заключение» wait (SENT_TO_DOCTOR fold branch).
    sent_on: date | None = None
    awaiting_conclusion: bool = False
    send_id: int | None = None
    # fix-4 F2-59 §2/§3: the brain's live human summary, composed once at the
    # verdict and stored on the event — the card and the list SHOW what was
    # recorded, never a fresh LLM turn on a redraw. Empty string (not None)
    # mirrors `full_ru`/`full_uz` above; a legacy verdict has none and renders
    # byte-identically to before.
    composed_ru: str = ""
    composed_uz: str = ""
