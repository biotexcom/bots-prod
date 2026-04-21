"""PotentialCardData -- result of TraineeCardService.fetch_card."""

from __future__ import annotations

from dataclasses import dataclass

from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import CardMode
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finality import FinalState


@dataclass(frozen=True, slots=True)
class PotentialCardData:
    contact: Contact
    phones: list[ContactPhone]
    events: list[CandidateEvent]
    track_a: PeriodTrackState
    track_b: AnalysisTrackState
    track_c: OtherTrackState
    final: FinalState | None
    mode: CardMode
