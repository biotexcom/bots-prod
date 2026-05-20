"""TreatmentState — frozen dataclass for the 🤒 Treatment entity (Phase S36)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from potential.models.enums import TrackBStageKind


@dataclass(frozen=True, slots=True)
class TreatmentState:
    kind: TrackBStageKind = TrackBStageKind.EMPTY
    treatment_end_date: date | None = None
    extension_count: int = 0
    short_ru: str = ""
    short_uz: str = ""
    full_ru: str = ""
    full_uz: str = ""
    closed_at: date | None = None
    closed_reason_code: str | None = None
