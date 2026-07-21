"""PotentialCardData -- result of TraineeCardService.fetch_card."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import CardMode
from apps.potential.models.finale import FinalePreconditions
from apps.potential.models.pending_identity import PendingIdentity
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.finality import FinalState
from apps.potential.services.track_state.question_state import QuestionState
from apps.potential.services.track_state.verdict_plan import VerdictPlanState
from libs.models.contact import Contact
from libs.models.contact_phone import ContactPhone

if TYPE_CHECKING:
    from apps.potential.services.program_age_block import ProgramAgeBlock

# Phase S6 Phase 6 default — "not finalizable" sentinel used when callers
# build `PotentialCardData` without an explicit precondition fold (mostly
# pre-S6 unit tests). Production builds always go through
# `TraineeCardService.fetch_card`, which calls `compute_finale_preconditions`
# and threads the live result here.
_NOT_FINALIZABLE: Final[FinalePreconditions] = FinalePreconditions(
    met=False,
    previous_coke_event_id=None,
    previous_analysis_event_id=None,
)


@dataclass(frozen=True, slots=True)
class PotentialCardData:
    contact: Contact
    phones: list[ContactPhone]
    events: list[CandidateEvent]
    period: PeriodState
    coke: CokeState
    track_c: OtherTrackState
    analyses: AnalysesState = field(default_factory=AnalysesState)
    treatment: TreatmentState = field(default_factory=TreatmentState)
    doctor_1st: Doctor1stState = field(default_factory=Doctor1stState)
    doctor_2nd: Doctor2ndState = field(default_factory=Doctor2ndState)
    track_d: DifTrackState = field(default_factory=DifTrackState)
    final: FinalState | None = None
    mode: CardMode = CardMode.NORMAL
    # Phase S6 Phase 6 — populated by `TraineeCardService.fetch_card`.
    # Defaults to a `met=False` sentinel for backward compatibility with
    # pre-S6 test factories that don't compute preconditions; handlers and
    # renderers must read `met` and treat False as "no finalize button".
    finale_preconditions: FinalePreconditions = field(default=_NOT_FINALIZABLE)
    # 1d read-models (§D-4.8/§D-4.3): the 💬 unread-from-lab count and the
    # ⚠️ «жду ответа: та же ли девушка» flag — threaded from the shared fold.
    unseen_lab_msgs: int = 0
    unseen_doctor_msgs: int = 0  # f7 §4.10
    pending_identity: PendingIdentity | None = None
    # fix-3 §4.5: the ONE age/program rule, computed per fetch — renders/handlers
    # derive colors + guards from it on EVERY render.
    age_block: ProgramAgeBlock | None = None
    # ф6 §4.1: the live doctor-plan picture — plan hints + advisor STATE read it.
    verdict_plan: VerdictPlanState = field(default_factory=VerdictPlanState)
    # f9 §4.11: the girl's doctor question — the line renders and gates read
    # THIS field; the producer belts re-fold `card.events` through the same
    # `compute_question_state` instead (one derivation function either way).
    question: QuestionState = field(default_factory=QuestionState)
