"""Track state frozen dataclasses. Only 'empty' variant is populated in S1b."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from selection.models.enums import TrackStateKind


@dataclass(frozen=True, slots=True)
class PeriodTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY
    expected: date | None = None
    overdue_days: int = 0


@dataclass(frozen=True, slots=True)
class AnalysisTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY


@dataclass(frozen=True, slots=True)
class OtherTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY
