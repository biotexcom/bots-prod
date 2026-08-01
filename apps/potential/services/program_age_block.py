"""compute_program_age_block — ONE home for every age/program block (fix-3 §4.5).

Owner architecture (разбор 07-08): one rule — many consumers. Card mode,
button styling, handler guards, the MCP tool gates and the advisor STATE all
derive from THIS pure function on every render/call; nobody paints buttons by
command. Flags only — each consumer keeps its own wording."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import TYPE_CHECKING, Literal

from apps.potential.common.constants import (
    DONOR_AGE_MAX_INCLUSIVE,
    SURROGATE_AGE_MAX_INCLUSIVE,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import EventType, ProgramType, TrackBStageKind
from apps.potential.services.track_state.age_pin import AgePin
from apps.potential.services.track_state.effective_program import (
    compute_effective_program,
    is_surrogate_reject_event,
)
from libs.core.timezone import business_today
from libs.models.age import age_from_dob

if TYPE_CHECKING:
    from apps.potential.models.card_data import PotentialCardData

# The effective programs whose DIF is not injected HERE (donor ДИФ is never
# injected; сурмама+донор gets it later in Kyiv) — fix-3 §4.5D.
_DIF_BLOCKED_PROGRAMS: frozenset[str] = frozenset({"donor", "surrogate_donor"})


class AgeSource(StrEnum):
    PASSPORT = "passport"
    ANKETA = "anketa"


@dataclass(frozen=True, slots=True)
class ProgramAgeBlock:
    age: int | None
    source: AgeSource | None  # which age we are looking at
    full_stop: bool  # PASSPORT age > 40 → hard stop (AGE_STOP)
    soft_age_warning: bool  # ANKETA-only age > 40 (no passport DOB)
    donor_blocked_by: Literal["age", "doctor"] | None
    dif_blocked_by_program: bool  # effective program ∈ {donor, surrogate_donor}

    @property
    def donor_blocked(self) -> bool:
        """Donor programs closed. Derived — never a field, so the ‹blocked
        flag› and ‹cause› can never disagree on a hand-built instance."""
        return self.donor_blocked_by is not None


def compute_program_age_block(
    *,
    dob: date | None,
    anketa_age: int | None,
    effective_program: str | None,
    donor_rejected: bool,
    today: date | None = None,
    pin: AgePin | None = None,
) -> ProgramAgeBlock:
    t = today if today is not None else business_today()
    age: int | None
    source: AgeSource | None
    if pin is not None and pin.age is not None:
        # F2-65 §7: she is IN the process, so the gates read the age she ENTERED
        # with — a birthday mid-process closes nothing. Still the passport age
        # (the pin is derived from dob), so `source` does not move; a passport
        # revealing an over-limit age re-pins it and stops her at once.
        age, source = pin.age, AgeSource.PASSPORT
    elif dob is not None:
        age, source = age_from_dob(dob, today=t), AgeSource.PASSPORT
    elif anketa_age is not None:
        age, source = anketa_age, AgeSource.ANKETA
    else:
        age, source = None, None
    over_max = age is not None and age > SURROGATE_AGE_MAX_INCLUSIVE
    donor_blocked_by: Literal["age", "doctor"] | None
    if donor_rejected:
        donor_blocked_by = "doctor"
    elif age is not None and age > DONOR_AGE_MAX_INCLUSIVE:
        donor_blocked_by = "age"
    else:
        donor_blocked_by = None
    return ProgramAgeBlock(
        age=age,
        source=source,
        full_stop=source is AgeSource.PASSPORT and over_max,
        soft_age_warning=source is AgeSource.ANKETA and over_max,
        donor_blocked_by=donor_blocked_by,
        dif_blocked_by_program=effective_program in _DIF_BLOCKED_PROGRAMS,
    )


# ---------------------------------------------------------------------------
# ф6 §4.4 — ConduitGates: the ONE computed ДИФ/Вылет gate.
# Reads FOLDED states only (Doctor1stState/Doctor2ndState merge legacy +
# conveyor branches); the ONE events-derived input is a boolean the caller
# passes in (`donor_switch_after_reject`). §5-G7: never re-reads raw events.
# ---------------------------------------------------------------------------

type GateCause = Literal[
    "donor_program",
    "surrogate_donor_program",
    "verdict_pending",
    "cure_first",
    "rejected_stop",
    "doctor2_pending",
    "doctor2_rejected",
    "both_doctors",
    # f9 §4.7: the doctor closed сурмама BEFORE any analyses — DIF is a
    # surrogate-only step, so it reddens while the 🧪 analyses stay alive.
    "surrogate_pre_entry",
    # …and when donor is closed too (by age, a pre-entry ruling, or a REAL d2
    # reject — `donor_blocked_by == "doctor"` covers both) with no d1 reject.
    "pre_entry_stop",
]

# Legacy verdict → conveyor bucket (§4.16-A mapping): ok≈approved,
# treatment_needed≈cure_first, rejected≈rejected.
_POSITIVE_VERDICTS: frozenset[str] = frozenset({"ok", "approved"})
_CURE_FIRST_VERDICTS: frozenset[str] = frozenset({"treatment_needed", "cure_first"})


@dataclass(frozen=True, slots=True)
class ConduitGates:
    """The computed ДИФ/Вылет gate: each cause (or None=open) + the reject stop."""

    dif_cause: GateCause | None  # None = open
    flight_cause: GateCause | None
    full_stop: bool  # §4.1-6 reject stop (replaces _is_doctor_rejected)


def _doctor_stage(verdict: str | None, awaiting: bool) -> str | None:
    """Bucket a doctor's folded state into the gate's vocabulary, or None when
    the girl has NO doctor history (arming variant А keeps today's behaviour).

    fix-4 F2-67: `preliminary_approved` buckets as **pending**, deliberately.
    Left unmapped it would fall through to `None` = "no doctor history" and
    silently OPEN ДИФ/Вылет for a girl whose panel is admittedly incomplete —
    the exact thing the state exists to prevent (F2-68 §7). «Ждём заключение
    врача» is the honest closed-gate wording until the state earns its own
    cause; the owner has not ruled on a dedicated popup."""
    if verdict == "rejected":
        return "rejected"
    if verdict in _CURE_FIRST_VERDICTS:
        return "cure_first"
    if verdict == "preliminary_approved":
        return "pending"
    if verdict in _POSITIVE_VERDICTS:
        return "approved"
    if awaiting:
        return "pending"
    return None


def _surrogate_chain(d1_stage: str | None, *, full_stop: bool) -> GateCause | None:
    """The pure-surrogate cause chain — ДИФ and Вылет share it (§4.3-G)."""
    if full_stop:
        return "rejected_stop"
    if d1_stage == "cure_first":
        return "cure_first"
    if d1_stage == "pending":
        return "verdict_pending"
    return None


def _donor_flight(d2_stage: str | None, *, full_stop: bool) -> GateCause | None:
    """Pure-donor Вылет — red until doctor-2 «подходит» (§4.3-G)."""
    if full_stop:
        return "rejected_stop"
    if d2_stage is None:  # arming: no d2 history → today's behaviour
        return None
    if d2_stage == "cure_first":
        return "cure_first"
    if d2_stage == "pending":
        return "verdict_pending"
    if d2_stage == "approved":
        return None
    # rejected → closed for good (pure-donor reject, §4.1-7). f7 T14 bug #3:
    # the honest cause — "doctor2_pending" here made the popup promise a
    # verdict that already landed.
    return "doctor2_rejected"


def _both_doctors_flight(
    doctor_1st: Doctor1stState,
    doctor_2nd: Doctor2ndState,
    d1_stage: str | None,
    d2_stage: str | None,
    *,
    full_stop: bool,
) -> GateCause | None:
    """сурмама+донор Вылет — red until BOTH resolve positively (§4.4-1)."""
    if full_stop:
        return "rejected_stop"
    if d1_stage is None and d2_stage is None:  # arming
        return None
    d1_approved = d1_stage == "approved"
    d2_approved = d2_stage == "approved"
    # fix-5: the §4.4-1 RARE CHAIN retires (F2-67 «УПРОЩЕНИЕ», kept by F2-68) —
    # a d2 «лечение» followed by a later d1 «добро» no longer opens the flight.
    # The GATE itself is untouched (clarify C2, F2-68 case-4 п.6): the flight
    # opens when BOTH doctors are finally green, and only then.
    if d1_approved and d2_approved:
        return None
    return "both_doctors"


def compute_conduit_gates(
    *,
    age_block: ProgramAgeBlock | None,
    effective_program: str | None,
    doctor_1st: Doctor1stState,
    doctor_2nd: Doctor2ndState,
    program_switched_to_donor_after_reject: bool,
    surrogate_denied_pre_entry: bool = False,
    donor_closed: bool = False,
) -> ConduitGates:
    """Compute the ДИФ/Вылет gate from folded states + the donor-switch flag.

    f9 §4.7: the two pre-entry inputs are fold-DERIVED booleans the caller
    passes in (G7 — this function never re-reads raw events)."""
    d1_stage = _doctor_stage(doctor_1st.verdict, doctor_1st.awaiting_conclusion)
    d2_stage = _doctor_stage(doctor_2nd.verdict, doctor_2nd.awaiting_conclusion)

    # full_stop (§4.4-4): latest d1 rejected AND NOT the donor try running/won.
    d1_rejected = doctor_1st.kind is TrackBStageKind.CLOSED_NEGATIVE
    donor_try_active = (
        program_switched_to_donor_after_reject and doctor_2nd.verdict != "rejected"
    )
    full_stop = d1_rejected and not donor_try_active
    # f9 §4.7: both programs closed pre-entry, with no REAL d1 reject behind it
    # — the same full stop, but its own popup («до анализов»).
    pre_entry_stop = surrogate_denied_pre_entry and donor_closed and not full_stop
    full_stop = full_stop or pre_entry_stop

    # ДИФ (§4.4-2): program cause first (verdict-independent), then the d1 chain.
    if age_block is not None and age_block.dif_blocked_by_program:
        dif_cause: GateCause | None = (
            "donor_program"
            if effective_program == ProgramType.DONOR
            else "surrogate_donor_program"
        )
    else:
        dif_cause = _surrogate_chain(d1_stage, full_stop=full_stop)

    # Вылет (§4.4-3): by effective program.
    if effective_program == ProgramType.DONOR:
        flight_cause = _donor_flight(d2_stage, full_stop=full_stop)
    elif effective_program == ProgramType.SURROGATE_DONOR:
        flight_cause = _both_doctors_flight(
            doctor_1st, doctor_2nd, d1_stage, d2_stage, full_stop=full_stop
        )
    else:  # pure surrogate (or None) — the mirror of ДИФ minus program causes
        flight_cause = _surrogate_chain(d1_stage, full_stop=full_stop)

    if pre_entry_stop:
        # She can only be archived — both surfaces say so with the same cause.
        dif_cause = flight_cause = "pre_entry_stop"
    elif dif_cause is None and surrogate_denied_pre_entry:
        # Сурмама closed, donor still open: DIF reddens, the flight chain is
        # deliberately NOT extended (clarify 10) — analyses stay alive.
        dif_cause = "surrogate_pre_entry"

    return ConduitGates(
        dif_cause=dif_cause, flight_cause=flight_cause, full_stop=full_stop
    )


def donor_switch_after_reject(events: Iterable[CandidateEvent]) -> bool:
    """True iff a PROGRAM_SWITCHED{program:donor, decided_by:doctor} exists with
    an id GREATER than the latest d1-rejecting event (§4.4-4 donor-try lift)."""
    latest_reject_id = 0
    switches: list[int] = []
    for ev in events:
        p = ev.payload
        # primary-and-transition C3: "what is a surrogate rejection" has ONE
        # home. The two AGGREGATIONS stay separate on purpose — this asks WHEN
        # she was last rejected (ordering, never lifted by a later verdict);
        # `is_surrogate_rejected` asks whether her LATEST ruling is a reject.
        if is_surrogate_reject_event(ev):
            latest_reject_id = ev.id
        elif (
            ev.event_type == EventType.PROGRAM_SWITCHED
            and p.get("program") == "donor"
            and p.get("decided_by") == "doctor"
        ):
            switches.append(ev.id)
    return latest_reject_id > 0 and any(sid > latest_reject_id for sid in switches)


def conduit_gates_for_card(card: PotentialCardData) -> ConduitGates:
    """The card-scoped wire: fold-derived states + the one events-derived flag."""
    return compute_conduit_gates(
        age_block=card.age_block,
        effective_program=compute_effective_program(
            card.contact.program_type, card.events
        ),
        doctor_1st=card.doctor_1st,
        doctor_2nd=card.doctor_2nd,
        program_switched_to_donor_after_reject=donor_switch_after_reject(card.events),
        surrogate_denied_pre_entry=card.question.surrogate_denied_pre_entry,
        donor_closed=card.age_block.donor_blocked if card.age_block else False,
    )
