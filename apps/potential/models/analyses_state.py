"""AnalysesState — frozen dataclass for the 🧪 Analyses entity (Phase S36)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from apps.potential.models.enums import TrackBStageKind


@dataclass(frozen=True, slots=True)
class Deviation:
    """One out-of-reference parameter from an ANALYSES_COLLECTED payload
    (§D-4.2). Reference is AS PRINTED on the lab form (§9А(в))."""

    panel_item: str
    name: str
    value: str
    unit: str
    reference: str
    flag: Literal["above", "below"]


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
    # 1d receive (§D-4.2): the lab send this stage is anchored to (kept on a
    # closed state — the render + resolve paths key on it), the day she came,
    # and the collected panel's out-of-reference parameters.
    send_id: int | None = None
    came_on: date | None = None
    deviations: tuple[Deviation, ...] = ()
