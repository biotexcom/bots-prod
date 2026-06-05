"""Track state frozen dataclasses.

PeriodTrackState (S4), OtherTrackState (S6) each carry every field the renderer
or the next handler needs. (The legacy monolithic Track B state was removed once
the list and card both read the four per-stage states — design §4, Level 1.)

Phase S13 sub-scope A: each track-state grows `full_ru`/`full_uz` populated from
the source event's `payload["full_ru"]`/`payload["full_uz"]` so the renderer can
emit `<blockquote expandable>` accordion bodies on the main card and sub-cards.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from potential.models.enums import TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind

DifPhase = Literal["rescheduled", "injected", "skipped"]
FlightPhase = Literal["rescheduled", "not_flown", "flown"]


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
    prev_close_reason: str | None = None
    closed_event_id: int = 0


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
    prev_close_reason: str | None = None
    closed_event_id: int = 0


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
    prev_close_reason: str | None = None
    closed_event_id: int = 0


@dataclass(frozen=True, slots=True)
class DifTrackState:
    dif_phase: DifPhase | None = None
    dif_date: date | None = None
    dif_full_ru: str = ""
    dif_full_uz: str = ""
    flight_phase: FlightPhase | None = None
    flight_date: date | None = None
    flight_full_ru: str = ""
    flight_full_uz: str = ""
    dif_prev_close: str | None = None
    flight_prev_close: str | None = None
    dif_event_id: int = 0
    flight_event_id: int = 0
