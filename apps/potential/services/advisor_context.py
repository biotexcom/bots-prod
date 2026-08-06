"""AdvisorContextBuilder — HISTORY + CURRENT STATE blocks for the curator prompt.

Design 2026-06-11 §4.2/D13: the builder performs one card fetch and is invoked
only on the FIRST input of a flow (caller-gated); chronology bounded
by the LATEST added_to_pipeline (strictly nothing from a previous cycle — not
even a marker); contact_reassigned renders as a transfer line INSIDE the
chronology; embedded full_ru note texts are quoted verbatim (they are data).
All labels English — the model translates per OUTPUT-LANGUAGE.
"""

from __future__ import annotations

from dataclasses import replace
from enum import StrEnum
from typing import TYPE_CHECKING, Any

import structlog

from apps.potential.common.constants import PASSPORT_FRESH_DAYS
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.repositories.passport_repo import (
    PassportRecord,
    PassportRepository,
)
from apps.potential.services.identity_search import open_identity_pairs
from apps.potential.services.program_age_block import conduit_gates_for_card
from apps.potential.services.track_state.effective_program import (
    compute_effective_program,
    is_donor_rejected,
)
from apps.potential.services.track_state.primaries import compute_primaries
from apps.potential.services.track_state.question_state import (
    QuestionStateKind,
)
from libs.core.timezone import TASHKENT, business_today


class HistoryScope(StrEnum):
    """Whose slice of the SAME source (candidate_events, current cycle). The
    reader (document_reader) gets NO history and never calls the builder."""

    MANAGER = "manager"  # everything — today's behaviour (default → zero change)
    # medical slice; conduit events (treatment/verdicts/Q&A) join _DOCTOR_EVENTS
    # as their surfaces ship (LAB2/MED-DOC). NEVER routing / manager-internal.
    DOCTOR = "doctor"
    LAB = "lab"  # ONLY its own uploads + its Q&A; NEVER routing / doctor decisions


# Per-scope event-type allow-lists (design §6). None = MANAGER = no filter.
# Conduit events (analyses_collected / sent_to_doctor / awaiting_more / Q&A) join
# the right set as their surfaces ship (LAB2 / MED-DOC).
_DOCTOR_EVENTS: frozenset[EventType] = frozenset(
    {
        EventType.ANALYSIS_SUBMITTED,
        EventType.ANALYSIS_RESULT,
        EventType.ANALYSIS_DONOR_RESULT,
        EventType.CONTACT_REJECTED,
        EventType.SENT_TO_DOCTOR,  # ф4: the conveyor dispatch to the doctor
        EventType.DOCTOR_VERDICT,  # ф5: the doctor's own pronounced verdict
        EventType.REPEAT_ENTRY_DECISION,  # f7 §4.6: the repeat-entry ruling
        # f9 §4.6-1: the pre-entry ruling. DOCTOR_MESSAGE stays OUT — the doctor
        # STATE reads open questions through `CaseBrainFacts.open_questions_ru`.
        EventType.PRE_ENTRY_DECISION,
    }
)
_LAB_EVENTS: frozenset[EventType] = frozenset(
    {
        EventType.ANALYSIS_SUBMITTED,
        # 1d §D-4.4: the lab sees its OWN uploads + the Q&A thread — never
        # routing (SENT_TO_LAB) or manager-internal events.
        EventType.LAB_MESSAGE,
        EventType.ANALYSES_COLLECTED,
    }
)
_SCOPE_EVENTS: dict[HistoryScope, frozenset[EventType]] = {
    HistoryScope.DOCTOR: _DOCTOR_EVENTS,
    HistoryScope.LAB: _LAB_EVENTS,
}

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import date

    from apps.potential.models.candidate_event import CandidateEvent
    from apps.potential.models.card_data import PotentialCardData
    from apps.potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)

# action_scheduled / action_* payload "kind" → English step name
# (values verified against the event writers, Task A1 Step 1).
_KIND_EN: dict[str, str] = {
    "period_waiting": "period waiting",
    "coke_course": "contraceptive course",
    "analysis": "analyses",
    "treatment": "treatment",
    "doctor_1st": "doctor 1st visit",
    "doctor_2nd": "doctor 2nd visit",
    "other": "Other blocker",
}


# The action date lives under a kind-specific key (each writer service names
# it after its own field). A payload carries exactly one of these, so scan the
# known keys and take the first present — new_* (reschedules) first, then the
# first-input keys. New writer key → add it here (verified against the services).
_DATE_KEYS: tuple[str, ...] = (
    "new_appointment_date",
    "new_expected_date",
    "new_start_date",
    "new_end_date",
    "new_scheduled_date",
    "new_date",
    "appointment_date",
    "expected_date",
    "start_date",
    "end_date",
    "scheduled_date",
    "period_date",
    "date",
)


def _q(p: dict[str, Any]) -> str:
    text = str(p.get("full_ru", "") or "")
    return f" «{text}»" if text else ""


def _date(p: dict[str, Any]) -> str:
    for key in _DATE_KEYS:
        value = p.get(key)
        if value:
            return str(value)
    return "?"


def _kind(p: dict[str, Any]) -> str:
    raw = str(p.get("kind", "") or "")
    return _KIND_EN.get(raw, raw or "action")


_KIND_CHASE_MAX_HOPS = 10


def _resolve_kind_via_chain(
    ev: CandidateEvent, events_by_id: dict[int, CandidateEvent]
) -> CandidateEvent:
    """fix-4 §4.7: ACTION_* follow-ups deliberately carry no `kind` (folds
    chain by previous_event_id — the writer contract is untouched); resolve
    the EFFECTIVE kind for RENDERING by walking the chain. The index is
    built from the FULL event list (grill §5.1: a reschedule may chain into
    a previous cycle). Bounded + visited-set against corrupt loops;
    unresolvable → returns the event as-is, and `_kind()` then renders the
    generic `action` label. This is the 1st RENDERING-side kind resolver
    (track_state/ has its own per-track chain walkers); extract a shared
    helper only on a 2nd rendering-side consumer (dry ladder 1/3)."""
    p = ev.payload or {}
    if p.get("kind") or not p.get("previous_event_id"):
        return ev
    visited: set[int] = set()
    cur = p
    for _ in range(_KIND_CHASE_MAX_HOPS):
        try:
            prev_id = int(cur.get("previous_event_id", 0)) or None
        except (TypeError, ValueError):
            prev_id = None
        if prev_id is None or prev_id in visited:
            break
        visited.add(prev_id)
        parent = events_by_id.get(prev_id)
        if parent is None:
            break
        kind = (parent.payload or {}).get("kind")
        if kind:
            # payload COPY — CandidateEvent.payload is a live shared dict
            # (its own docstring forbids in-place mutation).
            return replace(ev, payload={**p, "kind": str(kind)})
        cur = parent.payload or {}
    logger.debug("advisor_kind_chain_unresolved", event_id=ev.id)
    return ev


def _render_generic(ev: CandidateEvent, p: dict[str, Any]) -> str:
    return f"{str(ev.event_type).replace('_', ' ')}{_q(p)}"


_EVENT_RENDERERS: dict[EventType, Callable[[CandidateEvent, dict[str, Any]], str]] = {
    EventType.ADDED_TO_PIPELINE: lambda ev, p: "added to pipeline",
    EventType.ACTION_SCHEDULED: lambda ev, p: (
        f"{_kind(p)} scheduled for {_date(p)}{_q(p)}"
    ),
    EventType.ACTION_EXTENDED: lambda ev, p: (
        f"{_kind(p)} rescheduled to {_date(p)}{_q(p)}"
    ),
    EventType.ACTION_CANCELLED: lambda ev, p: f"{_kind(p)} cancelled{_q(p)}",
    EventType.ACTION_COMPLETED: lambda ev, p: f"{_kind(p)} completed{_q(p)}",
    EventType.ANALYSIS_SUBMITTED: lambda ev, p: f"analyses submitted{_q(p)}",
    EventType.ANALYSIS_RESULT: lambda ev, p: (
        f"doctor's verdict: {p.get('verdict', '?')}{_q(p)}"
    ),
    EventType.ANALYSIS_DONOR_RESULT: lambda ev, p: (
        f"2nd doctor donor verdict: {p.get('verdict', '?')}{_q(p)}"
    ),
    EventType.SENT_TO_DOCTOR: lambda ev, p: (
        f"sent to doctor {'1' if p.get('duty') == 'surrogate_verdict' else '2'} "
        f"(round {p.get('round_no', '?')}, {len(p.get('slots') or [])} items)"
    ),
    # ф5 §4.9: the conveyor verdict — kind + motivation (+ plan size when any).
    # f7 policy B: an approved verdict may carry NO motivation — no dangling «».
    EventType.DOCTOR_VERDICT: lambda ev, p: (
        f"doctor {'1' if p.get('duty') == 'surrogate_verdict' else '2'} verdict: "
        f"{p.get('kind', '?')}"
        + (f" — «{p.get('motivation', '')}»" if p.get("motivation") else "")
        + (f" (plan: {len(p.get('plan') or [])} steps)" if p.get("plan") else "")
    ),
    # f7 §4.6: the repeat-entry ruling (card render lands in f9).
    EventType.REPEAT_ENTRY_DECISION: lambda ev, p: (
        f"repeat-entry ruling ({p.get('clinician_kind', '?')}): "
        f"{p.get('answer', '?')}"
        + (f" from {p.get('when_date')}" if p.get("when_date") else "")
        + (f" — «{p.get('note', '')}»" if p.get("note") else "")
    ),
    # f9 §4.2: a manager DOCTOR_MESSAGE carrying a `question` key is the ask
    # itself; everything else keeps the plain wording the generic renderer gave.
    EventType.DOCTOR_MESSAGE: lambda ev, p: (
        f"question to the doctor: «{p.get('text_ru') or p.get('text_uz') or ''}»"
        if isinstance(p.get("question"), dict) and p.get("direction") == "manager"
        else "doctor message"
    ),
    # f9 §4.6-1: the pre-entry ruling — the answer, its month/condition and the
    # deny reason, attributed to the clinician who voiced it.
    EventType.PRE_ENTRY_DECISION: lambda ev, p: (
        f"pre-entry ruling ({p.get('clinician_kind', '?')}): {p.get('answer', '?')}"
        + (f" from {p.get('when_date')}" if p.get("when_date") else "")
        + (f" — «{p.get('motivation', '')}»" if p.get("motivation") else "")
        + (f" ({p.get('condition')})" if p.get("condition") else "")
    ),
    # f9 §4.9: withdrawn before the doctor answered — the reason stays here.
    # READ-ONLY since change 16 item 5: no writer, pre-change rows only.
    EventType.DOCTOR_QUESTION_CANCELLED: lambda ev, p: (
        f"question withdrawn by the manager{_q(p)}"
    ),
    EventType.CONTACT_REJECTED: lambda ev, p: (
        f"doctor rejected the candidate (global stop){_q(p)}"
    ),
    EventType.CONTACT_ARCHIVED: lambda ev, p: f"archived{_q(p)}",
    EventType.CONTACT_RETURNED_TO_QUEUE: lambda ev, p: (
        f"returned to the call queue{_q(p)}"
    ),
    EventType.CONTACT_JOINED_PROGRAM: lambda ev, p: "joined the program",
    EventType.CONTACT_NOT_JOINED_PROGRAM: lambda ev, p: f"did not join{_q(p)}",
    EventType.COKE_EXTENDED: lambda ev, p: f"contraceptive course extended{_q(p)}",
    EventType.DIF_INJECTED: lambda ev, p: "Diferelin injected",
    EventType.DIF_SKIPPED: lambda ev, p: f"Diferelin injection cancelled{_q(p)}",
    EventType.DIF_RESCHEDULED: lambda ev, p: (
        f"Diferelin rescheduled to {_date(p)}{_q(p)}"
    ),
    EventType.FLOWN: lambda ev, p: "flew out — joined the program",
    EventType.NOT_FLOWN: lambda ev, p: f"did not fly{_q(p)}",
    EventType.FLIGHT_RESCHEDULED: lambda ev, p: (
        f"flight rescheduled to {_date(p)}{_q(p)}"
    ),
    EventType.CONTACT_REASSIGNED: lambda ev, p: (
        f"transferred to manager {p.get('to_manager_name', '?')}"
    ),
    # 1c §4.5: registered renderers, NOT the generic fallback — the brain
    # reads HISTORY to see its own dispatch and any suspected identity link.
    EventType.SENT_TO_LAB: lambda ev, p: (
        f"analyses sent to lab (lab {p.get('lab_id', '?')}) "
        f"for {p.get('appointment_date', '?')}{_q(p)}"
    ),
    EventType.CONTACT_LINK_SUSPECTED: lambda ev, p: (
        f"possible same person as contact {p.get('other_contact_id', '?')} "
        f"(matched: {', '.join(p.get('matched_on', []) or ['?'])})"
    ),
    # 1d §D-4.4: the receive loop — the brain answers «что там у неё?» from
    # HISTORY, so every lab milestone + Q&A message renders.
    EventType.LAB_CAME: lambda ev, p: f"came to the lab on {p.get('came_on', '?')}",
    EventType.LAB_NO_SHOW: lambda ev, p: "lab reported a no-show",
    EventType.ANALYSES_COLLECTED: lambda ev, p: (
        f"analyses collected ({len(p.get('deviations') or [])} deviations)"
    ),
    EventType.LAB_MESSAGE: lambda ev, p: (
        f"lab message: «{p.get('text_ru') or p.get('text_uz') or ''}»"
        if p.get("direction") == "lab"
        else f"question to the lab: «{p.get('text_ru') or p.get('text_uz') or ''}»"
    ),
    # Read-marker plumbing, not history — an empty body is filtered out by
    # the builder (never a dangling dated line).
    EventType.PARTNER_MESSAGES_SEEN: lambda ev, p: "",
    EventType.IDENTITY_CHECK_PENDING: lambda ev, p: (
        f"identity confirmation pending (contact {p.get('other_contact_id', '?')})"
    ),
    EventType.IDENTITY_REFUTED: lambda ev, p: (
        f"identity answered: NOT the same person as contact "
        f"{p.get('other_contact_id', '?')}"
    ),
    EventType.PROGRAM_SWITCHED: lambda ev, p: (
        f"program switched: {p.get('prev_program') or 'not set'} → "
        f"{p.get('program', '?')} (decided by {p.get('decided_by', 'manager')})"
        f"{_q(p)}"
    ),
}


def _render_body(ev: CandidateEvent) -> str:
    p = ev.payload or {}
    return _EVENT_RENDERERS.get(ev.event_type, _render_generic)(ev, p)


def _render_event(ev: CandidateEvent) -> str:
    # fix-4 §4.8: manager-facing chronology dates in business time — the
    # exact pattern _passport_part already uses (timezone.md registry row).
    local_date = ev.created_at.astimezone(TASHKENT).date()
    return f"{local_date.isoformat()} — {_render_body(ev)}"


def _current_cycle(events: list[CandidateEvent]) -> list[CandidateEvent]:
    """D13: everything since the LATEST added_to_pipeline, nothing before."""
    start = 0
    for i, ev in enumerate(events):
        if ev.event_type == EventType.ADDED_TO_PIPELINE:
            start = i
    return events[start:]


def _stage(label: str, kind: StrEnum, detail: str = "") -> str:
    k = str(kind)
    status = "none" if k == "empty" else k.replace("_", " ")
    return f"{label}: {status}{detail}"


def _analyses_part(card: PotentialCardData) -> str:
    """The `analyses` state line — shared by the MANAGER and conduit scopes."""
    an = card.analyses
    an_detail = ""
    if an.kind == TrackBStageKind.ACTIVE and an.came_on:
        # 1d: she already came — the brain must not re-suggest a dispatch.
        an_detail = f" (came {an.came_on}, waiting)"
    elif an.kind == TrackBStageKind.ACTIVE and an.appointment_date:
        an_detail = f" (appointment {an.appointment_date})"
    elif an.submitted_at:
        an_detail = f" (submitted {an.submitted_at})"
    return _stage("analyses", an.kind, an_detail)


def _treatment_part(card: PotentialCardData) -> str:
    """The `treatment` state line — shared by the MANAGER and DOCTOR scopes."""
    tr = card.treatment
    if tr.kind == TrackBStageKind.ACTIVE and tr.treatment_end_date:
        return f"treatment: active until {tr.treatment_end_date}"
    return _stage("treatment", tr.kind)


def _expiry_note(expiry: date | None, *, today: date) -> str:
    """The passport's own expiry, as a FACT for the brain to voice once. It is a
    warning, never a gate — the manager decides (owner 2026-07-31)."""
    if expiry is None:
        return ""
    if expiry < today:
        return f", expired {expiry.isoformat()}"
    return f", expires {expiry.isoformat()}"


def _passport_part(passport: PassportRecord | None) -> str:
    if passport is None:
        return "passport: none on file"
    today = business_today()
    expiry = _expiry_note(passport.expiry_date, today=today)
    read_date = (
        passport.created_at.astimezone(TASHKENT).date() if passport.created_at else None
    )
    if read_date is None:
        return f"passport: № {passport.passport_no} (dob {passport.dob}{expiry})"
    age_days = (today - read_date).days
    freshness = (
        "fresh, reusable"
        if age_days <= PASSPORT_FRESH_DAYS
        else "stale — older than 2 months"
    )
    return (
        f"passport: № {passport.passport_no} (dob {passport.dob}, "
        f"read {read_date.isoformat()} — {freshness}{expiry})"
    )


def _question_block_lines(card: PotentialCardData, *, donor_blocked: bool) -> list[str]:
    """f9 §4.7/§4.13: the pre-entry STATE lines the manager brain refuses from,
    plus the donor HINT (the manager decides — never auto-chained)."""
    lines: list[str] = []
    if card.question.surrogate_denied_pre_entry and not donor_blocked:
        lines.append(
            "surrogate closed by the doctor pre-entry; donor available — the "
            "manager may ASK the doctor about donor (hint, never auto)"
        )
    if card.question.kind is QuestionStateKind.OPEN:
        lines.append(
            "doctor question open — no second ask until it is answered or cancelled"
        )
    return lines


def _blocks_part(card: PotentialCardData) -> str | None:
    """fix-3 §4.5G: the computed blocks, MANAGER scope only — the brain
    refuses blocked asks BEFORE any confirm from this line."""
    b = card.age_block
    if b is None:
        return None
    parts: list[str] = []
    if b.full_stop:
        parts.append(f"all programs closed (passport age {b.age} > 40)")
    elif b.soft_age_warning:
        parts.append(f"anketa age {b.age} unconfirmed — needs a passport")
    if b.donor_blocked:
        if b.donor_blocked_by == "age":
            cause = f"age {b.age} > 31"
        elif card.question.donor_denied_pre_entry and not is_donor_rejected(
            card.events
        ):
            # f9 §4.7: closed by the doctor BEFORE analyses — not a d2 reject.
            cause = "donor closed by the doctor pre-entry"
        else:
            cause = "2nd doctor rejected"
        parts.append(f"donor programs closed ({cause})")
    parts.extend(_question_block_lines(card, donor_blocked=b.donor_blocked))
    if b.dif_blocked_by_program:
        program = compute_effective_program(card.contact.program_type, card.events)
        parts.append(f"DIF: blocked by program ({program})")
    # ф6 §4.15-3: the computed ДИФ/Вылет gate line so the brain refuses a
    # blocked ask BEFORE any confirm. English labels; emit only when blocked.
    gates = conduit_gates_for_card(card)
    if gates.dif_cause is not None or gates.flight_cause is not None:
        dif = f"blocked ({gates.dif_cause})" if gates.dif_cause else "open"
        flight = f"blocked ({gates.flight_cause})" if gates.flight_cause else "open"
        parts.append(f"dif: {dif} · flight: {flight}")
    if not parts:
        return None
    return "age/program blocks: " + "; ".join(parts)


def _doctor_plan_part(card: PotentialCardData) -> str | None:
    """ф6 §4.15-3 / f7 T14: the numbered doctor plan — remaining + started
    steps, numbered CONTINUOUSLY 1..n over the shown list (done steps omitted).
    `_resolve_plan_stamp` maps the brain-passed number back over the SAME
    shown order, so display and stamp always agree."""
    shown = [s for s in card.verdict_plan.steps if not s.done]
    if not shown:
        return None
    items: list[str] = []
    for idx, s in enumerate(shown, start=1):
        icon = "🤒" if s.step == "treatment" else "🧪"
        started = " (started)" if s.started else ""
        items.append(f"step {idx} {icon} {s.text_ru}{started}")
    return "doctor plan: " + " · ".join(items)


def _open_identity_question_part(card: PotentialCardData) -> str | None:
    """The confrontation she has not answered yet — C19 (b), the owner's own
    addition: «она не может пропустить этот ход, Клод скажет нажми одну из
    кнопок, он умный и должен напомнить, сообщение уже висит».

    The FACT only. The code never writes the reminder sentence and never picks an
    emoji (queue §11 (4)) — the brain says it in his own words, every time, and
    he never re-posts the confrontation: the message with its buttons is still
    hanging in the chat.

    Derived with the SAME predicate the search's `pending` column uses
    (`identity_search.open_identity_pairs`), so «is it still open» has ONE
    source of truth rather than two that can disagree."""
    open_pairs = open_identity_pairs(card.events)
    if not open_pairs:
        return None
    cards = ", ".join(f"№{other}" for other in open_pairs)
    return (
        f"open identity question: she has NOT answered which girl this is "
        f"({cards}); the message with the buttons is still in the chat — ask her "
        f"to press one before doing anything else, and never re-post it"
    )


def _render_current_state(
    card: PotentialCardData, passport: PassportRecord | None
) -> str:
    parts: list[str] = []
    # F-B6 (live acceptance 2026-07-06): the brain could not reuse a saved
    # passport or the set program — neither surfaced in its context. These two
    # identification lines exist ONLY in the MANAGER scope.
    program = card.contact.program_type
    parts.append(f"program: {program}" if program else "program: not set")
    if compute_primaries(card.events).started:
        # primary-and-transition §4.9(b) / C15: the brain must be able to refuse
        # the switch in WORDS before it ever calls the tool (the f9 pre-entry
        # precedent — a code gate the brain cannot see is a gate it walks into).
        parts.append(
            "program authority: her doctor — the first analysis of this cycle "
            "is accepted; never call set_switch_program, relay her wish"
        )
    parts.append(_passport_part(passport))
    open_question = _open_identity_question_part(card)
    if open_question:
        parts.append(open_question)
    blocks = _blocks_part(card)
    if blocks:
        parts.append(blocks)
    period_detail = (
        f" (expected {card.period.expected})" if card.period.expected else ""
    )
    parts.append(_stage("period", card.period.kind, period_detail))
    coke_detail = (
        f" (day {card.coke.coke_day}/{card.coke.coke_total_days})"
        if card.coke.coke_day
        else ""
    )
    parts.append(_stage("coke", card.coke.kind, coke_detail))
    parts.append(_analyses_part(card))
    d1_detail = (
        f" (visit {card.doctor_1st.scheduled_date})"
        if card.doctor_1st.scheduled_date
        else ""
    )
    parts.append(_stage("doctor 1st", card.doctor_1st.kind, d1_detail))
    parts.append(_treatment_part(card))
    parts.append(_stage("doctor 2nd", card.doctor_2nd.kind))
    plan_line = _doctor_plan_part(card)
    if plan_line:
        parts.append(plan_line)
    parts.append(_stage("Other blocker", card.track_c.kind))
    if card.track_d.dif_date:
        parts.append(f"DIF: {card.track_d.dif_date}")
    if card.track_d.flight_date:
        parts.append(f"flight: {card.track_d.flight_date}")
    return "; ".join(parts)


def _render_state_for_scope(
    card: PotentialCardData, scope: HistoryScope, passport: PassportRecord | None
) -> str:
    if scope is HistoryScope.MANAGER:
        return _render_current_state(card, passport)
    parts: list[str] = [_analyses_part(card)]
    if scope is HistoryScope.DOCTOR:
        # medical: analyses + doctor stages + treatment; NO period/coke/money/
        # DIF-flight. (Stages render their *kind*, e.g. "doctor 1st: done"; the
        # verdict *text* surfaces via the history events, not this state line.)
        parts.append(_stage("doctor 1st", card.doctor_1st.kind))
        parts.append(_treatment_part(card))
        parts.append(_stage("doctor 2nd", card.doctor_2nd.kind))
    return "; ".join(parts)


class AdvisorContextBuilder:
    __slots__ = ("_card_fetcher", "_passports")

    def __init__(
        self, card_fetcher: CardFetcher, passports: PassportRepository
    ) -> None:
        self._card_fetcher = card_fetcher
        self._passports = passports

    async def build_advisor_context(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        scope: HistoryScope = HistoryScope.MANAGER,
    ) -> str:
        card = await self._card_fetcher.fetch_card(
            contact_id=contact_id, telegram_id=telegram_id
        )
        passport = (
            await self._passports.latest_for_contact(contact_id)
            if scope is HistoryScope.MANAGER
            else None
        )
        events_by_id = {e.id: e for e in card.events}
        events = [
            _resolve_kind_via_chain(ev, events_by_id)
            for ev in _current_cycle(card.events)
        ]
        allowed = _SCOPE_EVENTS.get(scope)
        if allowed is not None:
            events = [ev for ev in events if ev.event_type in allowed]
        history = (
            "\n".join(_render_event(ev) for ev in events if _render_body(ev))
            or "(no events)"
        )
        state = _render_state_for_scope(card, scope, passport)
        return f"HISTORY:\n{history}\nCURRENT STATE:\n{state}"
