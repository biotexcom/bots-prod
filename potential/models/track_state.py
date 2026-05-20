"""Track state frozen dataclasses.

PeriodTrackState (S4), AnalysisTrackState (S5), OtherTrackState (S6) each carry
every field the renderer or the next handler needs.

Phase S13 sub-scope A: each track-state grows `full_ru`/`full_uz` populated from
the source event's `payload["full_ru"]`/`payload["full_uz"]` so the renderer can
emit `<blockquote expandable>` accordion bodies on the main card and sub-cards.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from potential.models.enums import TrackBStageKind, TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind

DifPhase = Literal["rescheduled", "injected", "skipped"]
FlightPhase = Literal["rescheduled", "not_flown", "flown"]

AnalysisSubstage = Literal[
    "appointment",
    "doctor_1st_waiting",
    "treatment",
    "donor_2nd_waiting",
    "doctor_1st",
    "doctor_2nd",
    "treatment_closed",
]


@dataclass(frozen=True, slots=True)
class PeriodTrackState:
    period_kind: PeriodKind = PeriodKind.EMPTY
    coke_kind: CokeKind = CokeKind.EMPTY

    # WAITING-only fields (period):
    expected: date | None = None
    overdue_days: int = 0
    extension_count: int = 0
    waiting_event_id: int | None = None

    # S20a: period date preserved for multi-line card rendering.
    period_date: date | None = None

    # ACTIVE-only fields (coke):
    coke_start: date | None = None
    coke_day: int = 0
    coke_event_id: int | None = None

    # CLOSED fields:
    closed_at: date | None = None
    closed_reason_code: str | None = None
    coke_total_days: int = 0
    closed_reason_ru: str = ""
    closed_reason_uz: str = ""

    # S31: split accordion fields — each subtrack owns its own text.
    period_full_ru: str = ""
    period_full_uz: str = ""
    coke_full_ru: str = ""
    coke_full_uz: str = ""


@dataclass(frozen=True, slots=True)
class PeriodState:
    kind: PeriodKind = PeriodKind.EMPTY
    expected: date | None = None
    overdue_days: int = 0
    extension_count: int = 0
    waiting_event_id: int | None = None
    period_date: date | None = None
    closed_at: date | None = None
    closed_reason_code: str | None = None
    closed_reason_ru: str = ""
    closed_reason_uz: str = ""
    full_ru: str = ""
    full_uz: str = ""


@dataclass(frozen=True, slots=True)
class CokeState:
    kind: CokeKind = CokeKind.EMPTY
    coke_start: date | None = None
    coke_day: int = 0
    coke_event_id: int | None = None
    closed_at: date | None = None
    coke_total_days: int = 0
    closed_reason_code: str | None = None
    closed_reason_ru: str = ""
    closed_reason_uz: str = ""
    extension_count: int = 0
    full_ru: str = ""
    full_uz: str = ""


@dataclass(frozen=True, slots=True)
class AnalysisTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY

    # Phase S14 Rule 10 — substage discriminator. Drives the icon/label split:
    #   appointment        → 🧪 Анализы          (active or no_show closed)
    #   doctor_1st_waiting → 🥼 1-й врач         (active, post-submit pre-verdict)
    #   doctor_1st         → ✅/❌ 1-й врач      (CLOSED_* with verdict)
    #   treatment          → ❌ Лечение          (CLOSED_NEGATIVE not_treated)
    #   donor_2nd_waiting / doctor_2nd → S15 (sur+donor program)
    #   None               → TREATMENT_ACTIVE / EMPTY (no per-stage label)
    substage: AnalysisSubstage | None = None

    # ANALYSIS_ACTIVE -- appointment phase (S5):
    appointment_date: date | None = None
    appointment_event_id: int | None = None
    is_retake: bool = False
    overdue_days: int = 0
    extension_count: int = 0

    # ANALYSIS_ACTIVE -- submitted phase (post [✅ Сдала]):
    submitted_at: date | None = None
    submitted_event_id: int | None = None
    result_date: date | None = None
    days_since_submit: int = 0

    # Verdict from analysis_result event:
    verdict: str | None = None  # "ok" | "treatment_needed" | "rejected"

    # TREATMENT_ACTIVE fields:
    treatment_description_ru: str = ""
    treatment_description_uz: str = ""
    treatment_end_date: date | None = None
    treatment_event_id: int | None = None
    treatment_extension_count: int = 0
    # S13: latest treatment event's `short_*` (≤20 char) for the «»-quoted
    # token in the active-treatment line. Distinct from
    # treatment_description_* which concatenates extensions with "\n+ " and
    # would render unreadable inside «».
    short_ru: str = ""
    short_uz: str = ""

    # CLOSED_* fields (success or negative):
    closed_at: date | None = None
    closed_reason_code: str | None = None
    closed_reason_ru: str = ""
    closed_reason_uz: str = ""

    # S13: bilingual full-text body for the active/closed-state expandable accordion.
    full_ru: str = ""
    full_uz: str = ""

    # S15a: donor-verdict fields (sur+donor program only).
    analysis_result_event_id: int | None = None
    donor_verdict_at: date | None = None
    donor_short_ru: str = ""
    donor_short_uz: str = ""
    donor_full_ru: str = ""
    donor_full_uz: str = ""

    # S32: per-stage independent state (submenu button colors + dispatch).
    analyses_kind: TrackBStageKind = TrackBStageKind.EMPTY
    doctor_1st_kind: TrackBStageKind = TrackBStageKind.EMPTY
    treatment_kind: TrackBStageKind = TrackBStageKind.EMPTY
    doctor_2nd_kind: TrackBStageKind = TrackBStageKind.EMPTY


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

    # S13: bilingual full-text body for the active/closed-state expandable accordion.
    full_ru: str = ""
    full_uz: str = ""


@dataclass(frozen=True, slots=True)
class DifTrackState:
    dif_phase: DifPhase | None = None
    dif_date: date | None = None
    dif_short_ru: str = ""
    dif_short_uz: str = ""
    dif_full_ru: str = ""
    dif_full_uz: str = ""
    flight_phase: FlightPhase | None = None
    flight_date: date | None = None
    flight_short_ru: str = ""
    flight_short_uz: str = ""
    flight_full_ru: str = ""
    flight_full_uz: str = ""
