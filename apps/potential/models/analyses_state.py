"""AnalysesState — frozen dataclass for the 🧪 Analyses entity (Phase S36)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from apps.potential.models.enums import TrackBStageKind


@dataclass(frozen=True, slots=True)
class AnalysesState:
    kind: TrackBStageKind = TrackBStageKind.EMPTY
    appointment_date: date | None = None
    appointment_event_id: int | None = None
    extension_count: int = 0
    is_retake: bool = False
    submitted_at: date | None = None
    closed_at: date | None = None
    closed_reason_code: str | None = None
    full_ru: str = ""
    full_uz: str = ""
    closed_event_id: int = 0
