"""Shared event fold — single source for all folded track states.

DRY (python-design-patterns rule-of-three): ListPageService, FilterCountsService,
and TraineeCardService all folded the same compute_* functions over the same
events. This module is that one source: the 4 common tracks (period / coke /
track_c / track_d), the 4 per-stage Track B boxes
(analyses / doctor_1st / doctor_2nd / treatment), finality, and card mode. The
card service additionally computes finale preconditions on top of these states.

Per python-design-patterns: start with a function, not a class. `FoldedStates`
is a frozen value record (not a service); the work is the pure `fold_card_states`
function.
"""

from __future__ import annotations

import contextlib
import copy
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING

from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import CardMode, EventType, PriorityGroup
from apps.potential.models.identity import KEY_ORDER
from apps.potential.models.list_page import CandidateRow, ContactRow
from apps.potential.models.pending_identity import PendingIdentity
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state import (
    compute_card_mode,
    compute_coke,
    compute_finality,
    compute_period,
    compute_track_c,
    compute_track_d,
)
from apps.potential.services.track_state.compute_analyses import compute_analyses
from apps.potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from apps.potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd
from apps.potential.services.track_state.compute_treatment import compute_treatment
from apps.potential.services.track_state.effective_program import (
    compute_effective_program,
)
from apps.potential.services.track_state.finality import FinalState
from apps.potential.services.track_state.fresh_cycle import compute_is_fresh_cycle
from apps.potential.services.track_state.priority import compute_priority_group
from apps.potential.services.track_state.question_state import (
    QuestionState,
    compute_question_state,
)
from apps.potential.services.track_state.sort_key import compute_sort_key
from apps.potential.services.track_state.verdict_plan import (
    VerdictPlanState,
    compute_verdict_plan,
)

if TYPE_CHECKING:
    from apps.potential.services.program_age_block import ProgramAgeBlock


@dataclass(frozen=True, slots=True)
class FoldedStates:
    """The shared track states folded from one event list, once.

    Track B is the 4 per-stage boxes (analyses/doctor_1st/doctor_2nd/treatment)
    — list + card both read the SAME boxes (design §4, Level 1). The old
    monolithic Track B state is gone.
    """

    period: PeriodState
    coke: CokeState
    track_c: OtherTrackState
    track_d: DifTrackState
    final: FinalState | None
    mode: CardMode
    analyses: AnalysesState
    doctor_1st: Doctor1stState
    doctor_2nd: Doctor2ndState
    treatment: TreatmentState
    # 1d read-models (§D-4.8/§D-4.3) — pure folds, restart-proof: the 💬
    # unread-from-lab count and the ⚠️ same-girl-question-pending flag.
    unseen_lab_msgs: int = 0
    # f7 §4.10: the doctor-section sibling (DOCTOR_MESSAGE direction='doctor').
    unseen_doctor_msgs: int = 0
    pending_identity: PendingIdentity | None = None
    # ф6 §4.1: the live doctor-plan picture — the ONE source for every plan hint
    # (card + list + advisor STATE), started/done-aware, both doctors attributed.
    verdict_plan: VerdictPlanState = field(default_factory=VerdictPlanState)
    # f9 §4.11: the ONE doctor-question source — line, belts, gates and STATE.
    question: QuestionState = field(default_factory=QuestionState)


def unread_partner_message_events(
    events: list[CandidateEvent],
    *,
    event_type: EventType,
    direction: str,
    section: str,
) -> list[CandidateEvent]:
    """The generalized unseen fold (§D-4.8 + f7 Clarify 1): one pass collects
    the watermark AND the union of per-item `seen_event_ids`; unseen = rows
    with `id > watermark` and `id NOT IN` that union. Legacy watermark-only
    rows keep their exact old semantics."""
    seen_up_to = 0
    item_seen: set[int] = set()
    for ev in events:
        if (
            ev.event_type == EventType.PARTNER_MESSAGES_SEEN
            and ev.payload.get("section") == section
        ):
            raw_up_to = ev.payload.get("up_to_event_id")
            if raw_up_to is not None:
                with contextlib.suppress(TypeError, ValueError):
                    seen_up_to = max(seen_up_to, int(raw_up_to))
            for raw_id in ev.payload.get("seen_event_ids") or []:
                try:
                    item_seen.add(int(raw_id))
                except (TypeError, ValueError):
                    continue
    return [
        ev
        for ev in events
        if ev.event_type == event_type
        and ev.payload.get("direction") == direction
        and ev.payload.get("section") == section
        and ev.id > seen_up_to
        and ev.id not in item_seen
    ]


def compute_unseen_lab_msgs(
    events: list[CandidateEvent], *, section: str = "analyses"
) -> int:
    """Count LAB_MESSAGE(direction="lab") rows the manager has not seen."""
    return len(
        unread_partner_message_events(
            events,
            event_type=EventType.LAB_MESSAGE,
            direction="lab",
            section=section,
        )
    )


def compute_unseen_doctor_msgs(events: list[CandidateEvent]) -> int:
    """f7 §4.10: the doctor-section unseen count (relays + answers)."""
    return len(
        unread_partner_message_events(
            events,
            event_type=EventType.DOCTOR_MESSAGE,
            direction="doctor",
            section="doctor",
        )
    )


def compute_pending_identity(
    events: list[CandidateEvent],
) -> PendingIdentity | None:
    """The LAST IDENTITY_CHECK_PENDING not yet answered by a NEWER
    CONTACT_LINK_SUSPECTED or IDENTITY_REFUTED for the same pair (§D-4.3 —
    confirmed True or False, or a «нет, другая» refusal, all clear the
    question)."""
    pending: tuple[int, PendingIdentity] | None = None
    for ev in events:
        if ev.event_type == EventType.IDENTITY_CHECK_PENDING:
            try:
                other = int(ev.payload["other_contact_id"])
            except (KeyError, TypeError, ValueError):
                continue
            # Canonical + valid-only (mirrors identity_search): a bogus/mis-ordered
            # key from a corrupt payload can never reach the confrontation render.
            raw_keys = ev.payload.get("matched_on") or []
            matched = tuple(k for k in KEY_ORDER if k in raw_keys)
            pending = (
                ev.id,
                PendingIdentity(other_contact_id=other, matched_on=matched),
            )
        elif (
            ev.event_type
            in (EventType.CONTACT_LINK_SUSPECTED, EventType.IDENTITY_REFUTED)
            and pending is not None
            and ev.id > pending[0]
            and ev.payload.get("other_contact_id") == pending[1].other_contact_id
        ):
            pending = None
    return pending[1] if pending is not None else None


def fold_card_states(
    events: list[CandidateEvent],
    *,
    now: date,
    block: ProgramAgeBlock | None = None,
) -> FoldedStates:
    """Fold all track states: 4 common tracks + 4 per-stage Track B boxes.

    Order matters: `compute_card_mode` reads the four track states + finality.
    `block` (fix-3 §4.5B): supplied only by the card service — the list path
    has no DOB, so AGE_STOP stays card-only.
    """
    period = compute_period(events, now=now)
    coke = compute_coke(events, now=now)
    track_c = compute_track_c(events, now=now)
    track_d = compute_track_d(events)
    final = compute_finality(events)
    mode = compute_card_mode(events, (period, coke, track_c), final, block=block)
    analyses = compute_analyses(events, now=now)
    doctor_1st = compute_doctor_1st(events, now=now)
    doctor_2nd = compute_doctor_2nd(events, now=now)
    treatment = compute_treatment(events, now=now)
    # fix-2 C17: the badge counts keep their NAMES and change their SOURCE —
    # the conversation fold is the ONE place a message counts as unread, so a
    # [Прочитано] drops every consumer's badge in step. Imported here (not at
    # module level) because conversation_state imports this module's watermark
    # pass for legacy continuity (C13).
    from apps.potential.services.track_state.conversation_state import (
        ConversationPerformer,
        compute_conversation_state,
    )

    conversation = compute_conversation_state(events)
    return FoldedStates(
        period=period,
        coke=coke,
        track_c=track_c,
        track_d=track_d,
        final=final,
        mode=mode,
        analyses=analyses,
        doctor_1st=doctor_1st,
        doctor_2nd=doctor_2nd,
        treatment=treatment,
        unseen_lab_msgs=conversation.for_performer(
            ConversationPerformer.LAB
        ).unseen_count,
        unseen_doctor_msgs=(
            conversation.for_performer(ConversationPerformer.DOCTOR_1ST).unseen_count
            + conversation.for_performer(
                ConversationPerformer.DOCTOR_2ND
            ).unseen_count
        ),
        pending_identity=compute_pending_identity(events),
        verdict_plan=compute_verdict_plan(events),
        question=compute_question_state(events),
    )


def build_candidate_row(
    contact: ContactRow, events: list[CandidateEvent], *, now: date
) -> CandidateRow:
    """Fold one contact into a fully-computed CandidateRow.

    Single source for list rows AND the obzvon gate. Order matters:
    compute_priority_group reads card_mode + tracks; compute_sort_key reads
    priority_group. Do NOT collapse into one CandidateRow(...) call (PM-S11-24).
    """
    f = fold_card_states(events, now=now)
    is_fresh = compute_is_fresh_cycle(events)
    base = CandidateRow(
        id=contact.id,
        name=contact.name,
        pipeline_added_at=contact.pipeline_added_at,
        period=f.period,
        coke=f.coke,
        track_c=f.track_c,
        final=f.final,
        card_mode=f.mode,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        track_d=f.track_d,
        is_fresh_cycle=is_fresh,
        analyses=f.analyses,
        doctor_1st=f.doctor_1st,
        doctor_2nd=f.doctor_2nd,
        treatment=f.treatment,
        effective_program=compute_effective_program(contact.program_type, events),
        unseen_lab_msgs=f.unseen_lab_msgs,
        unseen_doctor_msgs=f.unseen_doctor_msgs,
        verdict_plan=f.verdict_plan,
        question=f.question,
    )
    group = compute_priority_group(base)
    with_group = copy.replace(base, priority_group=group)
    sk = compute_sort_key(with_group, now)
    return copy.replace(with_group, sort_key=sk)
