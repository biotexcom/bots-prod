"""Track state frozen dataclasses.

PeriodTrackState (S4), AnalysisTrackState (S5), OtherTrackState (S6) each carry
every field the renderer or the next handler needs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from potential.models.enums import TrackStateKind


@dataclass(frozen=True, slots=True)
class PeriodTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY

    # WAITING_PERIOD-only fields:
    expected: date | None = None
    overdue_days: int = 0
    extension_count: int = 0
    waiting_event_id: int | None = None

    # COKE_ACTIVE-only fields:
    coke_start: date | None = None
    coke_day: int = 0  # 1..21+ where 22+ means overdue / unconfirmed
    coke_event_id: int | None = None

    # CLOSED_* fields (success or negative):
    closed_at: date | None = None
    closed_reason_code: str | None = None
    coke_total_days: int = 0  # only meaningful when closed_reason_code is coke-related
    closed_reason_ru: str = ""
    closed_reason_uz: str = ""


@dataclass(frozen=True, slots=True)
class AnalysisTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY

    # ANALYSIS_ACTIVE -- appointment phase (S5):
    appointment_date: date | None = None
    appointment_event_id: int | None = None
    is_retake: bool = False
    overdue_days: int = 0
    extension_count: int = 0

    # ANALYSIS_ACTIVE -- submitted phase (post [✅ Пришла]):
    submitted_at: date | None = None
    submitted_event_id: int | None = None
    days_since_submit: int = 0

    # Verdict from analysis_result event:
    verdict: str | None = None  # "ok" | "treatment_needed" | "rejected"

    # TREATMENT_ACTIVE fields:
    treatment_description_ru: str = ""
    treatment_description_uz: str = ""
    treatment_end_date: date | None = None
    treatment_event_id: int | None = None
    treatment_extension_count: int = 0

    # CLOSED_* fields (success or negative):
    closed_at: date | None = None
    closed_reason_code: str | None = None
    closed_reason_ru: str = ""
    closed_reason_uz: str = ""


@dataclass(frozen=True, slots=True)
class OtherTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY

    # OTHER_ACTIVE-only fields:
    description_ru: str = ""
    description_uz: str = ""
    end_date: date | None = None
    overdue_days: int = 0
    extension_count: int = 0
    other_event_id: int | None = None

    # CLOSED_* fields (success or negative):
    closed_at: date | None = None
    closed_reason_code: str | None = None
    closed_reason_ru: str = ""
    closed_reason_uz: str = ""
