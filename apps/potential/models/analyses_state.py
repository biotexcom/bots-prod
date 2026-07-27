"""AnalysesState — frozen dataclass for the 🧪 Analyses entity (Phase S36)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from apps.potential.models.enums import TrackBStageKind


@dataclass(frozen=True, slots=True)
class Deviation:
    """One entry in an ANALYSES_COLLECTED deviations payload (§D-4.2). A `numeric`
    entry is an out-of-reference parameter (reference AS PRINTED on the lab form,
    §9А(в)); a `finding` entry is a ф3 УЗИ verdict — `label` + `finding_text` carry
    the region + the sonographer's words, and the numeric fields are unused."""

    panel_item: str
    name: str
    value: str
    unit: str
    reference: str
    # ф3 §4.4: a finding has no numeric direction — `flag` is None for kind="finding".
    flag: Literal["above", "below"] | None = None
    # ф3 §4.4: "numeric" default → old payloads (no `kind`) read as numeric.
    kind: Literal["numeric", "finding"] = "numeric"
    finding_text: str | None = None
    label: str | None = None  # RU region label for a finding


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
    # F2-33: does this reason belong on the CARD? The words are stored either
    # way — the archive must never lose a manager's formulation — and only this
    # flag decides whether the accordion shows them. Defaults TRUE so an absent
    # flag means «show it», mirroring the reader's legacy fallback: hiding is
    # something a writer must ASK for, never something silence causes.
    reason_important: bool = True
    full_uz: str = ""
    closed_event_id: int = 0
    # 1d receive (§D-4.2): the lab send this stage is anchored to (kept on a
    # closed state — the render + resolve paths key on it), the day she came,
    # and the collected panel's out-of-reference parameters.
    send_id: int | None = None
    came_on: date | None = None
    deviations: tuple[Deviation, ...] = ()
