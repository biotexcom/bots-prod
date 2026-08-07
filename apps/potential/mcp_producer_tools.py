"""The producer's write tools (1c §4.5) — the brain conducts, CODE keeps the
deterministic seatbelts. Self-registering on import (template: lab/mcp_tools);
surface-gated to MANAGER_ANALYSES only.

Seatbelts live HERE, not in the brain: no-second-active-send (fold check),
donor age on passport DOB (else anketa age), lab must be an active registry
row. A refusal is a NORMAL text result the brain relays (`is_error` unset).
Deps are resolved by opening a FRESH request sub-container (C15 / MCP1
lesson) — never a captured closed container. `ToolSignals` carries only
CODE-set facts: `deliver_committed` (set by `deliver_to_topic` strictly after
a successful dispatch, fix-4 §4.1) and `photo_file_ids`; the ✅ toast stays the
brain's pre-composed [[TOAST: …]], flashed on press."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Sequence
from dataclasses import asdict
from datetime import date
from typing import Any, Final, NamedTuple, get_args

import structlog
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.types import ReplyParameters
from dishka import AsyncContainer

from apps.potential.common.constants import (
    DONOR_AGE_MAX_INCLUSIVE,
    PASSPORT_FRESH_DAYS,
)
from apps.potential.errors import PassportDobMissingError
from apps.potential.mcp_producer_messages import ProducerMsg
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.repositories.lab_partners_reader import LabPartnersReader
from apps.potential.repositories.passport_repo import (
    DOC_TYPES,
    PassportRecord,
    PassportRepository,
)
from apps.potential.repositories.protocols import EventReader, EventWriter
from apps.potential.services.doctor_dispatch import DoctorDispatchService
from apps.potential.services.duty_routing import (
    duty_for_plan_doctor,
    duty_for_transition,
)
from apps.potential.services.identity_answer_service import IdentityAnswerService
from apps.potential.services.identity_search import IdentitySearchService
from apps.potential.services.passport_service import PassportApplyService
from apps.potential.services.program_age_block import compute_program_age_block
from apps.potential.services.protocols import CardFetcher, ProgramTypeSetter
from apps.potential.services.track_state.age_pin import compute_age_pin
from apps.potential.services.track_state.conversation_state import (
    DEFAULT_FILE_KIND,
    ConversationPerformer,
)
from apps.potential.services.track_state.effective_program import (
    is_donor_rejected,
    is_surrogate_rejected,
    latest_doctor_program_switch,
)
from apps.potential.services.track_state.pending_verdict import (
    pending_doctor_verdict,
)
from apps.potential.services.track_state.primaries import (
    PrimariesState,
    compute_primaries,
)
from apps.potential.services.track_state.question_state import (
    QuestionPerformer,
    QuestionStateKind,
    compute_question_state,
)
from apps.potential.services.track_state.verdict_plan import compute_verdict_plan
from libs.core.timezone import TASHKENT, business_today
from libs.doctor_link import (
    DoctorCaseNotFoundError,
    DoctorDispatcher,
    DoctorLinkDuty,
    QuestionAsk,
)
from libs.files.pdf_preview import first_page_jpeg, is_pdf
from libs.files.repo import FilesRepository
from libs.flows.observer_proposals import ProposalPressSide
from libs.lab_link import (
    LabChannelClosedError,
    LabDispatcher,
    LabLinkProgram,
    LabNotLoadedError,
)
from libs.llm.mcp.registry import (
    AssistantTool,
    ToolContext,
    ToolResult,
    ToolRun,
    all_tools,
    register_tool,
)
from libs.models.enums import SpeakerRole, Surface
from libs.repositories.protocols import ManagerAuthChecker
from libs.telegram.download import download_file_bytes
from libs.telegram.file_send import resolve_kind, upload_bytes_as_photo
from libs.telegram.speech import compose_relayed_speech

logger = structlog.get_logger(__name__)

# Derived from the port Literal — adding a 4th program is ONE edit in
# libs/lab_link (a drift-lock pins the app enums to the same set).
_PROGRAMS: list[str] = list(get_args(LabLinkProgram.__value__))
_DONOR_PROGRAMS = frozenset({"donor", "surrogate_donor"})
_SURROGATE_PROGRAMS = frozenset({"surrogate", "surrogate_donor"})

_SEND_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "lab_id": {"type": "integer", "description": "an ACTIVE lab from LABS:"},
        "program": {"enum": _PROGRAMS},
        "appointment_date": {
            "type": "string",
            "description": "when she goes to the lab, ISO YYYY-MM-DD",
        },
        "full_ru": {"type": "string"},
        "full_uz": {"type": "string"},
        "plan_step": {
            "type": "integer",
            "description": (
                "the doctor-plan step NUMBER from your STATE list this send "
                "executes — pass it when launching from the plan; never an id"
            ),
        },
    },
    "required": [
        "lab_id",
        "program",
        "appointment_date",
    ],
}

_LINK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "surname": {"type": "string", "description": "AS PRINTED in the passport"},
        "given_name": {"type": "string"},
        "patronymic": {"type": "string"},
        "dob": {"type": "string", "description": "date of birth, ISO YYYY-MM-DD"},
        "expiry_date": {
            "type": "string",
            "description": "when the passport expires, ISO YYYY-MM-DD",
        },
        "passport_no": {"type": "string"},
        "doc_type": {"enum": sorted(DOC_TYPES)},
        "mrz": {"type": "string", "description": "the MRZ lines verbatim, if read"},
        "linked_contact_id": {
            "type": "integer",
            "description": "the OTHER contact this girl matches (from the ladder)",
        },
        "confirmed_same_name": {
            "type": "boolean",
            "description": "did the manager confirm 'same person' on screen B?",
        },
        "matched_on": {
            "type": "array",
            "items": {"type": "string"},
            "description": "which keys matched in the last search_identity",
        },
        "confidence": {
            "enum": ["exact", "partial"],
            "description": "exact = №+name+DOB auto-link; partial = confirmed",
        },
    },
    "required": ["surname", "given_name", "passport_no", "doc_type"],
}

_PROGRAM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "program": {"enum": _PROGRAMS},
        "decided_by": {
            "enum": ["manager", "doctor"],
            "description": (
                "who decided; omit = manager (the doctor brain of Конвейер-2 "
                "sends doctor)"
            ),
        },
        "full_ru": {
            "type": "string",
            "description": "the switch REASON — required when the program changes",
        },
        "full_uz": {
            "type": "string",
            "description": "the switch REASON — required when the program changes",
        },
    },
    "required": ["program"],
}

_RESCHEDULE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "new_date": {
            "type": "string",
            "description": "the NEW lab visit date, ISO YYYY-MM-DD",
        },
        "full_ru": {"type": "string", "description": "the reason, Russian"},
        "full_uz": {"type": "string", "description": "the reason, Uzbek"},
        "important": {
            "type": "boolean",
            "description": (
                "show the reason on the card? (the record keeps it either way)"
            ),
        },
    },
    "required": ["new_date"],
}

_CLOSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "close_date": {
            "type": "string",
            "description": "ISO YYYY-MM-DD (omit = today)",
        },
        "full_ru": {"type": "string", "description": "the reason, Russian"},
        "full_uz": {"type": "string", "description": "the reason, Uzbek"},
    },
    "required": ["full_ru", "full_uz"],
}

_DELIVER_DOCTOR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text_ru": {
            "type": "string",
            "description": "the manager's message/question in Russian",
        },
        "doctor": {
            "type": "integer",
            "enum": [1, 2],
            "description": ("1 = the treatment/surrogacy doctor, 2 = the donor doctor"),
        },
    },
    "required": ["text_ru", "doctor"],
}

_DELIVER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text_uz": {"type": "string", "description": "the message, Uzbek"},
        "text_ru": {
            "type": "string",
            "description": "the RU original (kept in the history)",
        },
    },
    "required": ["text_uz"],
}

_SEARCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "passport_no": {"type": "string"},
        "dob": {"type": "string", "description": "ISO YYYY-MM-DD"},
    },
    "required": ["passport_no"],
}

_ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "other_contact_id": {
            "type": "integer",
            "description": "the matched card the manager answered about",
        },
        "answer": {
            "enum": ["refuted", "pending"],
            "description": '"refuted" = «нет, другая»; "pending" = «подожди/уточню»',
        },
        "matched_on": {
            "type": "array",
            "items": {"type": "string"},
            "description": "which keys matched (passport_no / dob / phone)",
        },
    },
    "required": ["other_contact_id", "answer"],
}


_CONFRONT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "passport_name": {
            "type": "string",
            "description": "the name you read on the passport, as printed",
        },
        "passport_no": {
            "type": "string",
            "description": "the passport № you just read — the code re-runs the "
            "search with it, so you never pass a candidate list",
        },
        "dob": {
            "type": "string",
            "description": "date of birth, ISO yyyy-mm-dd (optional)",
        },
    },
    "required": ["passport_name", "passport_no"],
}


def _text(text: str) -> ToolResult:
    return {"content": [{"type": "text", "text": text}]}


def _error(text: str) -> ToolResult:
    return {"content": [{"type": "text", "text": text}], "is_error": True}


def _with_note(result: ToolResult, note: str | None) -> ToolResult:
    """Append a code-guaranteed note to a tool's own answer, without restating
    the answer's text at the call site."""
    if note is None:
        return result
    content = result.get("content") or [{"type": "text", "text": ""}]
    text = f"{content[0].get('text', '')}{note}"
    return {"content": [{"type": "text", "text": text}]}


def _not_confirmed(ctx: ToolContext, tool: str) -> ToolResult | None:
    """№16a seatbelt: write-INTENT tools run ONLY on the ✅ turn (the adapter
    sets `confirmed=True` there and nowhere else). (fix-2: the old
    read-acknowledgement exception died with `mark_messages_seen` — reading
    belongs to the manager's read button on the thread, never to the brain.)"""
    if not ctx.confirmed:
        logger.info(
            f"producer_tool_{tool}_refused",
            manager_id=ctx.telegram_id,
            reason="not confirmed",
        )
        return _error(ProducerMsg.NOT_CONFIRMED)
    return None


# The write tools that declare a STAGE POINT — the line after their whole
# validation ladder and before their first side effect (fix-3 §4.6). Staging is
# OPT-IN per tool by design (grill §5.11): a tool absent from this set keeps the
# hard refusal, so a future write tool can never COMMIT on a compose turn just
# because nobody thought about it. `record_identity_answer` / `search_identity` /
# `read_file` are press-free and belong to neither list.
STAGEABLE_TOOLS: Final[frozenset[str]] = frozenset(
    {
        "link_by_passport",
        "send_to_lab",
        "reschedule_send",
        "close_send",
        "set_switch_program",
        "ask_lab",
        "deliver_to_topic",
        "ask_doctor",
        "deliver_to_doctor",
    }
)


async def _stage_or_refuse(
    ctx: ToolContext, tool: str, args: dict[str, Any]
) -> ToolResult | None:
    """The ✅ gate, at the STAGE POINT rather than at the top of the tool.

    Confirmed turn → None: the tool falls through to its side effect, byte
    identical to the pre-fix-3 behaviour. Unconfirmed on a surface that stages →
    park `{tool, args}` and answer `staged`; the ✅ press then executes the
    parked list in CODE, with no model turn in the path. Unconfirmed anywhere
    else → the old hard refusal."""
    if ctx.confirmed:
        return None
    if tool not in STAGEABLE_TOOLS or ctx.staging is None:
        return _not_confirmed(ctx, tool)
    await ctx.staging.append(tool, args)
    logger.info(
        "producer_tool_staged",
        tool=tool,
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
    )
    return _text(ProducerMsg.staged(tool))


def _no_contact(ctx: ToolContext, tool: str) -> ToolResult | None:
    """Finding #1 seatbelt: the girl's id is CODE-supplied (`ToolContext.
    contact_id`, set by the producer dialog) — NEVER a model arg. None means
    the tool ran outside a girl's dialog (or the FSM scratch was lost) —
    refuse loudly; a guessed/defaulted id would FK-crash or, worse, write to
    ANOTHER girl. Applied before arg parsing in every contact-scoped tool."""
    if ctx.contact_id is None:
        logger.error(
            f"producer_tool_{tool}_no_contact_in_context",
            manager_id=ctx.telegram_id,
        )
        return _error(ProducerMsg.NO_CONTACT_IN_CONTEXT)
    return None


def _refuse(
    ctx: ToolContext,
    tool: str,
    contact_id: int | None,
    reason: str,
    *,
    reply: str | None = None,
) -> ToolResult:
    """Refusal choke point: log `producer_tool_{tool}_refused` (manager + contact
    + reason) and return the tool text. `reply` overrides the default
    `refused: {reason}` when the manager-facing wording differs from the log
    reason (e.g. a Russian sentence vs an English reason)."""
    logger.info(
        f"producer_tool_{tool}_refused",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        reason=reason,
    )
    return _text(reply if reply is not None else f"refused: {reason}")


def _parse_date(raw: object) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(str(raw))
    except (ValueError, TypeError):
        return None


def _expiry_from_args(
    args: dict[str, Any], *, manager_id: int, contact_id: int
) -> date | None:
    """The passport's expiry as the eye read it, or None.

    Contrast dob (which gates age and REFUSES): an expiry never blocks
    anything, so an unreadable one is saved as NULL and logged as a WARNING
    (visible in logs, NOT paged to the error topic — ERROR+ only there) —
    never relayed to the manager, never a burnt turn."""
    raw = args.get("expiry_date")
    parsed = _parse_date(raw)
    if raw and parsed is None:
        logger.warning(
            "producer_link_expiry_unparsed",
            manager_id=manager_id,
            contact_id=contact_id,
            raw=str(raw),
        )
    return parsed


def _donor_rejected_blocked(events: object) -> str | None:
    """The deterministic B10 gate (review [2]): after a 🥼🥼 donor rejection
    the donor programs stay blocked no matter what the brain tries."""
    if is_donor_rejected(events):  # type: ignore[arg-type]  # card.events list
        return ProducerMsg.DONOR_REJECTED_FINAL
    return None


def _age_blocked(
    dob: date | None, contact_age: int | None, events: object = ()
) -> str | None:
    """D2: tool severity UNCHANGED — passport-first-else-anketa > 40 refuses
    (the card's two-tier softening is render-only).

    F2-65 §7: reads the PINNED age once she is in the process, so a birthday
    cannot start refusing a girl the tool accepted last week."""
    b = compute_program_age_block(
        dob=dob,
        anketa_age=contact_age,
        effective_program=None,
        donor_rejected=False,
        today=business_today(),
        pin=compute_age_pin(events, dob=dob),  # type: ignore[arg-type]
    )
    if b.full_stop or b.soft_age_warning:
        return ProducerMsg.surrogate_age_blocked(b.age)
    return None


def _donor_age_blocked(
    dob: date | None, contact_age: int | None, events: object = ()
) -> str | None:
    """The AUTHORITATIVE donor gate (design §4.5): passport DOB when present,
    else the stored anketa age. Returns the refusal reason or None. F2-65 §7:
    pinned once she has entered the process."""
    b = compute_program_age_block(
        dob=dob,
        anketa_age=contact_age,
        effective_program=None,
        donor_rejected=False,
        today=business_today(),
        pin=compute_age_pin(events, dob=dob),  # type: ignore[arg-type]
    )
    if b.age is None:
        return ProducerMsg.DONOR_AGE_UNVERIFIABLE
    if b.donor_blocked_by == "age":
        return ProducerMsg.donor_age_exceeds(b.age, DONOR_AGE_MAX_INCLUSIVE)
    return None


def _program_gate(
    program: str, dob: date | None, contact_age: int | None, events: object
) -> str | None:
    """Combined age + donor gate for the tools that SET/dispatch a program
    (send_to_lab, set_switch_program): age first, then — only for donor
    programs — the rejection + donor-age gates, in that order. Returns the
    refusal reason or None. NOTE: reschedule_send is age-ONLY (it re-dispatches
    an already-set program) — do NOT route it through here, or it would gain a
    donor check it must not have."""
    if (reason := _age_blocked(dob, contact_age, events)) is not None:
        return reason
    # f9 §4.7: a pre-entry deny closes the asked program for her in code — the
    # same gate that refuses donor programs after a d2 reject.
    question = compute_question_state(events)  # type: ignore[arg-type]
    if program in _SURROGATE_PROGRAMS and question.surrogate_denied_pre_entry:
        return ProducerMsg.SURROGATE_DENIED_PRE_ENTRY
    if program in _DONOR_PROGRAMS and question.donor_denied_pre_entry:
        return ProducerMsg.DONOR_DENIED_PRE_ENTRY
    if program in _SURROGATE_PROGRAMS and is_surrogate_rejected(events):  # type: ignore[arg-type]
        # primary-and-transition §4.5: a program the doctor has already closed is
        # never formally re-asked (the f9 pre-entry precedent). Free
        # correspondence is NEVER gated — `deliver_to_doctor` carries her wish,
        # and the doctor lifts it from his own surface with a newer verdict
        # (latest-wins).
        return ProducerMsg.SURROGATE_REJECTED_FINAL
    if program in _DONOR_PROGRAMS:
        return _donor_rejected_blocked(events) or _donor_age_blocked(
            dob, contact_age, events
        )
    return None


def _program_locked(
    program: str, primaries: PrimariesState, persisted: str | None
) -> bool:
    """primary-and-transition §4.3: past the boundary a send must carry her
    CURRENT program. Without this belt the Review-[10] auto-persist below turns
    `send_to_lab` into a program-switch backdoor past the wall
    `set_switch_program` guards — dispatch under a different program and the
    column silently follows. The legal path is the doctor's own
    `program_switched_by_doctor`, which flips the column FIRST."""
    return primaries.started and persisted is not None and program != persisted


def _stale_passport_note(row: PassportRecord | None) -> str | None:
    """vision-speed §4.5: a stale passport read WARNS, it never blocks (owner
    2026-07-31). A passport read on THIS turn is fresh by definition, so a
    row-less (staged-link) send has no note."""
    if row is None or row.created_at is None:
        return None
    read_date = row.created_at.astimezone(TASHKENT).date()
    if (business_today() - read_date).days <= PASSPORT_FRESH_DAYS:
        return None
    return ProducerMsg.passport_stale_note(read_date)


def _resolve_plan_stamp(
    args: dict[str, Any],
    events: Sequence[CandidateEvent],
    *,
    contact_id: int,
    telegram_id: int,
) -> dict[str, int | DoctorLinkDuty]:
    """ф6 §4.10 / f7 T14: the brain-passed `plan_step` is the CONTINUOUS index
    over the SHOWN (not-done) plan steps — the same list, in the same order, the
    advisor numbers 1..n. It resolves to that step's OWN verdict event id + its
    ORIGINAL order (F-Z8a: the brain carries the NUMBER, never an id). No plan
    on file / out of range → ignore the arg (the send stays valid, never
    refused)."""
    raw = args.get("plan_step")
    try:
        step = int(raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return {}
    if step <= 0:
        return {}
    shown = [s for s in compute_verdict_plan(events).steps if not s.done]
    if not shown:
        logger.info(
            "producer_tool_plan_step_ignored",
            contact_id=contact_id,
            manager_id=telegram_id,
            reason="no_verdict",
        )
        return {}
    if step > len(shown):
        logger.info(
            "producer_tool_plan_step_ignored",
            contact_id=contact_id,
            manager_id=telegram_id,
            reason="out_of_range",
        )
        return {}
    target = shown[step - 1]
    return {
        "verdict_event_id": target.verdict_event_id,
        "plan_step": target.order,
        # §4.7: the send remembers which doctor ORDERED it, so the collected
        # round reaches him instead of the program's default doctor (G6).
        "ordered_duty": duty_for_plan_doctor(target.doctor),
    }


# The ordering stamp's key set — ONE spelling shared by the writer
# (`_resolve_plan_stamp` above builds exactly these) and the reschedule copy
# (`_carried_stamp`), so a future 4th stamp key cannot be silently dropped on
# a re-dispatch (the C10 failure class).
_ORDERING_STAMP_KEYS: Final = ("verdict_event_id", "plan_step", "ordered_duty")


def _carried_stamp(prev: dict[str, Any]) -> dict[str, Any]:
    """C10: a re-dispatch keeps BOTH the round's ordering context and its
    doctor-plan mark. The reschedule payload rebuild copies only program / lab /
    passport / is_retake / supersedes_send_id, so both were lost — the ordering
    doctor fell back to the program mapping, and the doctor's step rendered "not
    started" forever (owner 2026-08-01: «это чиним обязательно»).

    Copied VERBATIM, never re-derived: the ordering doctor of a moved visit is
    still the doctor who ordered it. A previous payload without a key yields a
    new one without it (additive-only, `database.md` §20)."""
    return {key: prev[key] for key in _ORDERING_STAMP_KEYS if prev.get(key) is not None}


def _send_stamp(
    args: dict[str, Any],
    events: Sequence[CandidateEvent],
    primaries: PrimariesState,
    *,
    contact_id: int,
    telegram_id: int,
) -> dict[str, int | DoctorLinkDuty]:
    """The SENT_TO_LAB ordering stamp (§4.7): the plan step this send executes,
    and — for a post-primaries top-up with no plan step — the duty of the side a
    doctor-authorized transition ADDED. Absent keys fall back to today's
    program-based routing."""
    stamp = _resolve_plan_stamp(
        args, events, contact_id=contact_id, telegram_id=telegram_id
    )
    if "ordered_duty" in stamp or not primaries.started:
        return stamp
    switch = latest_doctor_program_switch(events)
    if switch is None:
        return stamp
    duty = duty_for_transition(switch.prev_program, switch.program)
    if duty is not None:
        stamp["ordered_duty"] = duty
    return stamp


async def _run_send_to_lab(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: C901, PLR0912
    logger.info(
        "producer_tool_send_to_lab_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    if (refusal := _no_contact(ctx, "send_to_lab")) is not None:
        return refusal
    assert ctx.contact_id is not None  # narrowed by _no_contact
    contact_id = ctx.contact_id
    try:
        lab_id = int(args["lab_id"])
        program = str(args["program"])
    except (KeyError, ValueError, TypeError):
        return _error(ProducerMsg.SEND_BAD_ARGS)
    if program not in _PROGRAMS:
        # The MCP input_schema enum is advisory (never enforced server-side) —
        # gate here so a hallucinated program refuses instead of crashing.
        return _error(ProducerMsg.unknown_program(program, _PROGRAMS))
    appointment = _parse_date(args.get("appointment_date"))
    if appointment is None:
        return _error(ProducerMsg.APPOINTMENT_DATE_ISO)
    async with ctx.container() as req:
        fetcher = await req.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        # Seatbelt 1 — no second active send (idempotency, design §4.5).
        if card.analyses.kind is TrackBStageKind.ACTIVE:
            return _refuse(
                ctx, "send_to_lab", contact_id, ProducerMsg.STAGE_ALREADY_ACTIVE
            )
        is_retake = card.analyses.kind in (
            TrackBStageKind.CLOSED_SUCCESS,
            TrackBStageKind.CLOSED_NEGATIVE,
        )
        # Seatbelt 2 — the tool resolves her LATEST passport itself (fix-3
        # §4.4): the model never carries internal ids (fix #1 pattern; F-Z8a:
        # a guessed id made reuse-sends impossible). Donor programs verify age.
        passports = await req.get(PassportRepository)
        row = await passports.latest_for_contact(contact_id)
        # fix-3 blocker (live 2026-07-31): on a NEW girl the passport is being
        # read on THIS very turn, so the table is still empty at COMPOSE time.
        # A link staged on the same turn IS the passport — the press executes it
        # first (PRESS_PRECEDENCE 0) and the row exists by the time the send runs.
        staged_link = (
            ctx.staging.staged_args("link_by_passport")
            if ctx.staging is not None
            else None
        )
        if row is None and staged_link is None:
            return _refuse(ctx, "send_to_lab", contact_id, ProducerMsg.SEND_NO_PASSPORT)
        # The note rides the STAGED reply only — see the stage point below.
        stale_note = _stale_passport_note(row)
        # The donor/age gate runs on the STAGED dob through the SAME parser the
        # link tool used, so the two can never disagree about a format (G6).
        dob = (
            row.dob if row is not None else _parse_date((staged_link or {}).get("dob"))
        )
        block = _program_gate(program, dob, card.contact.age, card.events)
        if block is not None:
            return _refuse(ctx, "send_to_lab", contact_id, block)
        primaries = compute_primaries(card.events)
        if _program_locked(program, primaries, card.contact.program_type):
            return _refuse(
                ctx, "send_to_lab", contact_id, ProducerMsg.SEND_PROGRAM_LOCKED
            )
        # Seatbelt 3 — the lab must be an active registry row.
        labs = await req.get(LabPartnersReader)
        if not any(lab.id == lab_id for lab in await labs.active_labs()):
            return _refuse(
                ctx, "send_to_lab", contact_id, ProducerMsg.lab_unknown(lab_id)
            )
        # STAGE POINT — every seatbelt above has passed; nothing has been
        # written yet (fix-3 §4.6).
        if (staged := await _stage_or_refuse(ctx, "send_to_lab", args)) is not None:
            # The note rides every PRE-PRESS reply this returns (the staged
            # park, and the rare unconfirmed refusal) — after the press it is
            # post-commit noise.
            return _with_note(staged, stale_note)
        assert row is not None  # narrowed: the press path always has the row
        dispatcher = await req.get(LabDispatcher)
        try:
            send_id = await dispatcher.create_send(
                contact_id=contact_id,
                lab_id=lab_id,
                program=program,  # runtime-gated against _PROGRAMS above
                passport_file_id=row.telegram_file_id,
                passport_name=f"{row.surname} {row.given_name}",
                appointment_date=appointment,
                # §4.6: the cycle logic stays potential-side (the events live
                # here); the lab side stays cycle-blind.
                carry_from_send_id=primaries.last_accepted_send_id,
            )
        except LabNotLoadedError:
            # Review [6]: the lab passed the LIVE-table seatbelt but is absent
            # from the lab side's boot-time registry snapshot (row inserted /
            # re-activated without a restart) — refuse cleanly, never crash.
            # The narrow type (raised BEFORE any insert) means a deep KeyError
            # from the post-commit snapshot/board path still propagates to the
            # mcp_tool_crashed choke point with its full traceback.
            logger.error(
                "producer_tool_send_lab_not_loaded",
                manager_id=ctx.telegram_id,
                contact_id=contact_id,
                lab_id=lab_id,
            )
            return _text(ProducerMsg.lab_not_loaded(lab_id))
        try:
            events = await req.get(EventWriter)
            await events.append(
                contact_id=contact_id,
                event_type=EventType.SENT_TO_LAB,
                payload={
                    "dialog_id": ctx.signals.dialog_id,  # ф2 two-way link
                    "send_id": send_id,
                    "lab_id": lab_id,
                    "program": program,
                    "appointment_date": appointment.isoformat(),
                    "is_retake": is_retake,
                    "passport_id": row.id,
                    "full_ru": str(args.get("full_ru", "") or ""),
                    "full_uz": str(args.get("full_uz", "") or ""),
                    # ф6 T11 + §4.7: the plan step this send executes AND the
                    # duty of the doctor who ordered it.
                    **_send_stamp(
                        args,
                        card.events,
                        primaries,
                        contact_id=contact_id,
                        telegram_id=ctx.telegram_id,
                    ),
                    # §4.6: which round this top-up was credited from. Additive
                    # (database.md §20) — a first round writes no key at all.
                    **(
                        {"carry_from_send_id": primaries.last_accepted_send_id}
                        if primaries.started
                        else {}
                    ),
                },
                created_by=ctx.telegram_id,
            )
        except Exception:
            # Review [5]: the send ROW is already committed (and posted to the
            # lab board) — crashing here would make the brain/manager retry and
            # create a DUPLICATE send. Return success, page the topic loudly:
            # the girl's stage stays non-ACTIVE until reconciled by hand.
            logger.exception(
                "producer_tool_send_event_write_failed",
                manager_id=ctx.telegram_id,
                contact_id=contact_id,
                send_id=send_id,
                lab_id=lab_id,
            )
            return _text(ProducerMsg.sent_event_write_failed(send_id))
        if card.contact.program_type != program:
            # Review [10]: the dispatched program is authoritative — persist it
            # even if the brain forgot set_switch_program (the old picker wrote
            # it deterministically on every entry).
            setter = await req.get(ProgramTypeSetter)
            updated = await setter.set_program_type(
                contact_id=contact_id,
                telegram_id=ctx.telegram_id,
                program_type=program,
            )
            if updated:
                try:
                    await events.append(
                        contact_id=contact_id,
                        event_type=EventType.PROGRAM_SWITCHED,
                        payload={
                            "dialog_id": ctx.signals.dialog_id,  # ф2 two-way link
                            "program": program,
                            "prev_program": card.contact.program_type,
                            "decided_by": "manager",
                            "full_ru": str(args.get("full_ru", "") or ""),
                            "full_uz": str(args.get("full_uz", "") or ""),
                        },
                        created_by=ctx.telegram_id,
                    )
                except Exception:
                    # The send row + SENT_TO_LAB are committed — a history
                    # event must not invite a duplicating retry (review [5]).
                    logger.exception(
                        "producer_tool_program_switched_write_failed",
                        manager_id=ctx.telegram_id,
                        contact_id=contact_id,
                        send_id=send_id,
                    )
    logger.info(
        "producer_tool_send_to_lab_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        send_id=send_id,
        lab_id=lab_id,
        is_retake=is_retake,
        passport_id=row.id,
    )
    return _text(ProducerMsg.sent(send_id))


async def _reupload_document_as_photo(
    ctx: ToolContext, *, mime: str | None, log_extra: dict[str, object]
) -> str | None:
    """F2-28 owner rule: a passport sent as an uncompressed DOCUMENT is
    re-uploaded as a PHOTO at save — every downstream post keeps photo
    semantics; the manager never cares which checkbox she used. Bytes come
    fresh from Telegram; the flash message is deleted at once.

    fix-3 (owner 2026-07-30, «на карточке паспорт должен быть фото»): a PDF
    scan is no longer refused — its first page is RENDERED and that picture
    becomes the stored photo, so the lab board, the doctor's card and the
    identity confrontation all get a FACE without each wiring bytes of its own.
    The PDF itself stays in the archive untouched. Anything that is neither an
    image nor a PDF → None: keep the document id, degrade loudly."""
    if mime is not None and not (mime.startswith("image/") or is_pdf(mime)):
        logger.warning(
            "passport_photo_normalize_failed", reason="non_image_mime", **log_extra
        )
        return None
    assert ctx.file_id is not None  # narrowed by the caller's own file gate
    try:
        # `bot.download` is outside the session-level retry middleware — its
        # mini-retry has ONE home now (libs.telegram.download).
        data = await download_file_bytes(ctx.bot, ctx.file_id)
    except (TelegramBadRequest, TelegramNetworkError) as e:
        logger.warning("passport_photo_normalize_failed", reason=str(e), **log_extra)
        return None
    if is_pdf(mime):
        # CPU-bound render — off the event loop (single-worker uvicorn).
        rendered = await asyncio.to_thread(first_page_jpeg, data)
        if rendered is None:
            logger.warning(
                "passport_photo_normalize_failed", reason="pdf_render", **log_extra
            )
            return None
        data = rendered
    # fix-3 §4.4: the bytes→photo_id trick has ONE home now (the board card's
    # photo-look arm needs the same move at post time).
    photo_id = await upload_bytes_as_photo(
        ctx.bot, ctx.telegram_id, data, filename="passport.jpg"
    )
    if photo_id is None:
        logger.warning("passport_photo_normalize_failed", reason="upload", **log_extra)
        return None
    logger.info("passport_photo_normalized", photo_id=photo_id, **log_extra)
    return photo_id


async def _run_link_by_passport(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: C901
    logger.info(
        "producer_tool_link_by_passport_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    if (refusal := _no_contact(ctx, "link_by_passport")) is not None:
        return refusal
    assert ctx.contact_id is not None  # narrowed by _no_contact
    contact_id = ctx.contact_id
    if ctx.file_id is None:
        # design F4: the photo ref is CODE-supplied, never a model arg.
        return _text(ProducerMsg.NO_PASSPORT_FILE)
    try:
        surname = str(args["surname"])
        given_name = str(args["given_name"])
        passport_no = str(args["passport_no"])
        doc_type = str(args["doc_type"])
    except (KeyError, ValueError, TypeError):
        return _error(ProducerMsg.LINK_BAD_ARGS)
    if doc_type not in DOC_TYPES:
        return _error(ProducerMsg.unknown_doc_type(doc_type))
    linked_raw = args.get("linked_contact_id")
    try:
        # Validated BEFORE the passport transaction (review [8]) — a garbage
        # value must not crash AFTER the row is committed.
        linked_id = int(linked_raw) if linked_raw is not None else None
    except (ValueError, TypeError):
        return _error(ProducerMsg.LINKED_CONTACT_ID_INT)
    dob = _parse_date(args.get("dob"))
    if args.get("dob") and dob is None:
        # A PRESENT but unparseable dob must refuse (the brain re-asks), never
        # silently save dob=NULL — the donor gate would then run on the weaker
        # anketa age and a duplicate search would lose its DOB arm.
        return _error(ProducerMsg.DOB_ISO)
    expiry_date = _expiry_from_args(
        args, manager_id=ctx.telegram_id, contact_id=contact_id
    )
    async with ctx.container() as req:
        files = await req.get(FilesRepository)
        file_row = await files.by_telegram_file_id(ctx.file_id)
        if file_row is None:
            # The C20 capture should have written this row — a passport
            # persisted without its files/GCS linkage signals a capture bug;
            # proceed (the telegram_file_id still identifies the photo) but
            # never silently.
            logger.warning(
                "producer_link_passport_file_row_missing",
                manager_id=ctx.telegram_id,
                contact_id=contact_id,
                telegram_file_id=ctx.file_id,
            )
        # STAGE POINT — args, dob and the file row are checked; the re-upload
        # below is already a side effect (fix-3 §4.6).
        if (
            staged := await _stage_or_refuse(ctx, "link_by_passport", args)
        ) is not None:
            return staged
        passport_file_id = ctx.file_id
        if ctx.file_kind == "document":
            normalized = await _reupload_document_as_photo(
                ctx,
                mime=file_row.mime if file_row is not None else None,
                log_extra={
                    "manager_id": ctx.telegram_id,
                    "contact_id": contact_id,
                },
            )
            passport_file_id = normalized or ctx.file_id
        apply_service = await req.get(PassportApplyService)
        try:
            passport_id, mrz_ok = await apply_service.apply(
                contact_id=contact_id,
                surname=surname,
                given_name=given_name,
                patronymic=str(args["patronymic"]) if args.get("patronymic") else None,
                dob=dob,
                passport_no=passport_no,
                doc_type=doc_type,  # type: ignore[arg-type]  # validated above
                mrz=str(args["mrz"]) if args.get("mrz") else None,
                telegram_file_id=passport_file_id,
                file_row_id=file_row.id if file_row is not None else None,
                created_by=ctx.telegram_id,
                expiry_date=expiry_date,
            )
        except PassportDobMissingError:
            # fix-4 §4.9: a dob-less read is refused at the service choke point;
            # relay a re-shoot ask (a NORMAL result, not is_error).
            return _refuse(
                ctx,
                "link_by_passport",
                contact_id,
                "dob missing",
                reply=ProducerMsg.PASSPORT_DOB_UNREADABLE,
            )
        if linked_id is not None:
            events = await req.get(EventWriter)
            await events.append(
                contact_id=contact_id,
                event_type=EventType.CONTACT_LINK_SUSPECTED,
                payload={
                    "dialog_id": ctx.signals.dialog_id,  # ф2 two-way link
                    "other_contact_id": linked_id,
                    "matched_on": [str(k) for k in args.get("matched_on") or []],
                    "confidence": str(args.get("confidence", "partial")),
                    "confirmed": bool(args.get("confirmed_same_name")),
                    "passport_id": passport_id,
                },
                created_by=ctx.telegram_id,
            )
    logger.info(
        "producer_tool_link_by_passport_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        passport_id=passport_id,
        mrz_ok=mrz_ok,
        linked_contact_id=args.get("linked_contact_id"),
    )
    result = f"passport_id={passport_id}"
    if mrz_ok is False:
        result += "; mrz_ok=false — show ⚠️ MRZ mismatch on the confirm"
    return _text(result)


async def _run_set_switch_program(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    logger.info(
        "producer_tool_set_switch_program_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    if (refusal := _no_contact(ctx, "set_switch_program")) is not None:
        return refusal
    assert ctx.contact_id is not None  # narrowed by _no_contact
    contact_id = ctx.contact_id
    try:
        program = str(args["program"])
    except KeyError:
        return _error(ProducerMsg.SWITCH_BAD_ARGS)
    if program not in _PROGRAMS:
        # Same advisory-schema gate as send_to_lab — an out-of-enum program
        # must never be PERSISTED by set_program_type.
        return _error(ProducerMsg.unknown_program(program, _PROGRAMS))
    decided_by = str(args.get("decided_by") or "manager")
    if decided_by not in ("manager", "doctor"):
        return _error(ProducerMsg.DECIDED_BY_INVALID)
    full_ru = str(args.get("full_ru", "") or "")
    full_uz = str(args.get("full_uz", "") or "")
    updated = False
    async with ctx.container() as req:
        passports = await req.get(PassportRepository)
        latest = await passports.latest_for_contact(contact_id)
        fetcher = await req.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        block = _program_gate(
            program,
            latest.dob if latest is not None else None,
            card.contact.age,
            card.events,
        )
        if block is not None:
            return _refuse(ctx, "set_switch_program", contact_id, block)
        if compute_primaries(card.events).started:
            # primary-and-transition §4.3: the boundary is the round's FIRST
            # ACCEPTED analysis (it REPLACES the fix-3 §4.14 came-gate — between
            # arrival and the first accept a switch is allowed again, the owner's
            # «пришла, но сдача сорвалась» escape). The wall never reads
            # `decided_by`: a doctor-decided switch rides his own surface
            # (`program_switched_by_doctor`), so the brain cannot lie past it.
            return _refuse(
                ctx,
                "set_switch_program",
                contact_id,
                "primaries_started",
                reply=ProducerMsg.SWITCH_AFTER_PRIMARIES,
            )
        prev_program = card.contact.program_type
        if (
            prev_program is not None
            and prev_program != program
            and (not full_ru.strip() or not full_uz.strip())
        ):
            # §D-4.6 discipline: a program CHANGE is always reasoned, both
            # languages; the first set needs none.
            return _error(ProducerMsg.SWITCH_REASON_REQUIRED)
        # STAGE POINT — the program gate and the reason belt have passed.
        if (
            staged := await _stage_or_refuse(ctx, "set_switch_program", args)
        ) is not None:
            return staged
        setter = await req.get(ProgramTypeSetter)
        updated = await setter.set_program_type(
            contact_id=contact_id,
            telegram_id=ctx.telegram_id,
            program_type=program,
        )
        if updated:
            events = await req.get(EventWriter)
            await events.append(
                contact_id=contact_id,
                event_type=EventType.PROGRAM_SWITCHED,
                payload={
                    "dialog_id": ctx.signals.dialog_id,  # ф2 two-way link
                    "program": program,
                    "prev_program": prev_program,
                    "decided_by": decided_by,
                    "full_ru": full_ru,
                    "full_uz": full_uz,
                },
                created_by=ctx.telegram_id,
            )
    logger.info(
        "producer_tool_set_switch_program_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        program=program,
        decided_by=decided_by,
        prev_program=prev_program,
        updated=updated,
    )
    return _text(ProducerMsg.program_set(program))


def _newest_send_payload(events: object, send_id: int) -> dict[str, Any] | None:
    """The newest SENT_TO_LAB payload of the ACTIVE send (C16) — the events
    are already on the fetched card, no extra query."""
    newest: dict[str, Any] | None = None
    for ev in events:  # type: ignore[attr-defined]  # card.events list
        if (
            ev.event_type == EventType.SENT_TO_LAB
            and ev.payload.get("send_id") == send_id
        ):
            newest = ev.payload
    return newest


def _reason_missing(args: dict[str, Any]) -> bool:
    """fix-6 T5 Step 4b (F2-36): a reschedule arriving without the manager's
    reason in BOTH languages. Whitespace does not count as a reason."""
    return not all(
        str(args.get(key, "") or "").strip() for key in ("full_ru", "full_uz")
    )


def _reschedule_preflight(
    ctx: ToolContext,
    args: dict[str, Any],
    contact_id: int,
    row: Any,
    card: Any,
) -> ToolResult | None:
    """Every refusal that must fire BEFORE the first side effect (`cancel_send`),
    so a refused reschedule leaves the live send untouched.

    Two gates: the age/program block (§D-4.13 names `reschedule_send` — it
    re-dispatches) and the fix-6 T5 F2-36 reason belt (owner 2026-07-28
    «добавь»). Each refusal IS the one free in-turn retry.
    """
    # lab-one §4.8: the boundary is the first accepted analysis of the cycle —
    # past it the round completes normally. CALLS the one fold and never reads
    # the boundary event itself (test_one_boundary.py). Before the boundary the
    # shipped escape survives: reschedule and cancel stay allowed after arrival.
    if compute_primaries(card.events).started:
        return _refuse(
            ctx,
            "reschedule_send",
            contact_id,
            "first analysis already accepted",
            reply=ProducerMsg.RESCHEDULE_AFTER_PRIMARIES,
        )
    age_block = _age_blocked(row.dob, card.contact.age, card.events)
    if age_block is not None:
        return _refuse(ctx, "reschedule_send", contact_id, age_block)
    if _reason_missing(args):
        return _refuse(
            ctx,
            "reschedule_send",
            contact_id,
            "reason_required",
            reply=(
                "refused: reason_required — every reschedule carries the "
                "manager's reason; ask her one short question and call "
                "reschedule_send again with full_ru and full_uz"
            ),
        )
    return None


async def _run_reschedule_send(args: dict[str, Any], ctx: ToolContext) -> ToolResult:  # noqa: C901
    logger.info(
        "producer_tool_reschedule_send_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    if (refusal := _no_contact(ctx, "reschedule_send")) is not None:
        return refusal
    assert ctx.contact_id is not None  # narrowed by _no_contact
    contact_id = ctx.contact_id
    new_date = _parse_date(args.get("new_date"))
    if new_date is None:
        return _error(ProducerMsg.NEW_DATE_ISO)
    async with ctx.container() as req:
        fetcher = await req.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        state = card.analyses
        if state.kind is not TrackBStageKind.ACTIVE:
            return _refuse(
                ctx,
                "reschedule_send",
                contact_id,
                "stage not active",
                reply=ProducerMsg.RESCHEDULE_STAGE_NOT_ACTIVE,
            )
        if state.send_id is None:
            # C16: a manual-flow-era ACTIVE stage (started by ACTION_SCHEDULED,
            # no lab send) — close it with close_send instead.
            return _refuse(
                ctx,
                "reschedule_send",
                contact_id,
                "active stage without a lab send",
                reply=ProducerMsg.RESCHEDULE_NO_SEND,
            )
        prev = _newest_send_payload(card.events, state.send_id)
        if prev is None:
            return _text(ProducerMsg.sent_event_not_found(state.send_id))
        try:
            lab_id = int(prev["lab_id"])
            program = str(prev["program"])
            passport_id = int(prev["passport_id"])
        except (KeyError, ValueError, TypeError):
            return _error(ProducerMsg.PREV_PAYLOAD_INCOMPLETE)
        # Ownership re-check like send_to_lab — never dispatch another girl's
        # passport off a stale payload.
        passports = await req.get(PassportRepository)
        row = await passports.get(passport_id)
        if row is None or row.contact_id != contact_id:
            return _text(ProducerMsg.passport_unavailable(passport_id))
        if (
            refusal := _reschedule_preflight(ctx, args, contact_id, row, card)
        ) is not None:
            return refusal
        # STAGE POINT — the preflight (age block + reason belt) has passed and
        # the live send is still untouched.
        if (staged := await _stage_or_refuse(ctx, "reschedule_send", args)) is not None:
            return staged
        dispatcher = await req.get(LabDispatcher)
        await dispatcher.cancel_send(state.send_id, reason="rescheduled")
        try:
            new_send_id = await dispatcher.create_send(
                contact_id=contact_id,
                lab_id=lab_id,
                program=program,  # from the committed dispatch — already gated
                passport_file_id=row.telegram_file_id,
                passport_name=f"{row.surname} {row.given_name}",
                appointment_date=new_date,
                # queue §9a iii: the replacement adopts her card and her topic
                # instead of the lab posting a second pair beside them.
                reschedule_of=state.send_id,
            )
        except LabNotLoadedError:
            logger.error(
                "producer_tool_send_lab_not_loaded",
                manager_id=ctx.telegram_id,
                contact_id=contact_id,
                lab_id=lab_id,
            )
            return _text(ProducerMsg.lab_not_loaded(lab_id))
        payload: dict[str, Any] = {
            "dialog_id": ctx.signals.dialog_id,  # ф2 two-way link
            "send_id": new_send_id,
            "lab_id": lab_id,
            "program": program,
            "appointment_date": new_date.isoformat(),
            # A reschedule keeps the CURRENT round (C16) — is_retake
            # is carried from state, never recomputed.
            "is_retake": state.is_retake,
            "passport_id": passport_id,
            "full_ru": str(args.get("full_ru", "") or ""),
            "full_uz": str(args.get("full_uz", "") or ""),
            "supersedes_send_id": state.send_id,
        }
        payload.update(_carried_stamp(prev))
        # fix-6 T5: the brain's materiality judgment, only when it made one —
        # an absent key keeps `reason_is_important`'s legacy fallback for every
        # event written before the brain had a say (database.md §20).
        if "important" in args:
            payload["important"] = bool(args["important"])
        try:
            events = await req.get(EventWriter)
            await events.append(
                contact_id=contact_id,
                event_type=EventType.SENT_TO_LAB,
                payload=payload,
                created_by=ctx.telegram_id,
            )
        except Exception:
            # Mirrors send_to_lab review [5]: the NEW send row is committed —
            # crashing would invite a duplicating retry. Loud + success.
            logger.exception(
                "producer_tool_send_event_write_failed",
                manager_id=ctx.telegram_id,
                contact_id=contact_id,
                send_id=new_send_id,
                lab_id=lab_id,
            )
            return _text(ProducerMsg.rescheduled_event_write_failed(new_send_id))
    logger.info(
        "producer_tool_reschedule_send_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        send_id=new_send_id,
        supersedes_send_id=state.send_id,
    )
    return _text(ProducerMsg.rescheduled(new_send_id))


async def _run_close_send(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    logger.info(
        "producer_tool_close_send_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    if (refusal := _no_contact(ctx, "close_send")) is not None:
        return refusal
    assert ctx.contact_id is not None  # narrowed by _no_contact
    contact_id = ctx.contact_id
    try:
        full_ru = str(args["full_ru"])
        full_uz = str(args["full_uz"])
    except KeyError:
        return _error(ProducerMsg.CLOSE_BAD_ARGS)
    if not full_ru.strip() or not full_uz.strip():
        # §D-4.6: refusals are ALWAYS written with the reason in both languages.
        return _error(ProducerMsg.CLOSE_FULL_NON_EMPTY)
    close_date = _parse_date(args.get("close_date"))
    if args.get("close_date") and close_date is None:
        return _error(ProducerMsg.CLOSE_DATE_ISO)
    async with ctx.container() as req:
        fetcher = await req.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        # ф4 close seatbelt (§4.12): a girl awaiting a doctor's conclusion cannot
        # be closed until his verdict lands — refuse before ANY write.
        if (blocking := pending_doctor_verdict(card)) is not None:
            return _refuse(
                ctx,
                "close_send",
                contact_id,
                "doctor verdict pending",
                reply=ProducerMsg.close_pending_verdict(blocking),
            )
        # lab-one §4.8: immediately after the pending-verdict seatbelt and
        # before ANY write — past the first accepted analysis the round
        # completes normally. CALLS the one fold (test_one_boundary.py).
        if compute_primaries(card.events).started:
            return _refuse(
                ctx,
                "close_send",
                contact_id,
                "first analysis already accepted",
                reply=ProducerMsg.CLOSE_AFTER_PRIMARIES,
            )
        state = card.analyses
        is_active = state.kind is TrackBStageKind.ACTIVE
        is_after_red = (
            state.kind is TrackBStageKind.CLOSED_NEGATIVE
            and state.closed_reason_code == "lab_no_show"
        )
        if not (is_active or is_after_red):
            return _refuse(
                ctx,
                "close_send",
                contact_id,
                "nothing to close",
                reply=ProducerMsg.NOTHING_TO_CLOSE,
            )
        # STAGE POINT — the pending-verdict seatbelt and the state checks have
        # passed; the cancel below is the first side effect.
        if (staged := await _stage_or_refuse(ctx, "close_send", args)) is not None:
            return staged
        if is_active and state.send_id is not None:
            dispatcher = await req.get(LabDispatcher)
            await dispatcher.cancel_send(state.send_id, reason="closed_by_manager")
        events = await req.get(EventWriter)
        await events.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "dialog_id": ctx.signals.dialog_id,  # ф2 two-way link
                "kind": "analysis",
                "reason_code": "no_show",
                "cancel_date": (close_date or business_today()).isoformat(),
                # The fold accepts BOTH the live-chain and the after-red path
                # through this anchor (Task 4).
                "supersedes_send_id": state.send_id,
                "full_ru": full_ru,
                "full_uz": full_uz,
            },
            created_by=ctx.telegram_id,
        )
    logger.info(
        "producer_tool_close_send_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        send_id=state.send_id,
    )
    return _text(ProducerMsg.CLOSED_NO_SHOW)


async def _close_answered_inbox_item(
    req: Any,
    ctx: ToolContext,
    *,
    contact_id: int,
    anchor: int,
    answer_msg_id: int,
) -> None:
    """The inbox reply's bookkeeping: per-item seen for the answered cluster +
    `record_relay_answered` on its proposal row (doctor-born items carry the
    proposal row id as their group_key). Failures log — the delivery already
    happened; the badge simply stays lit for a manual mark-read."""
    try:
        fetcher = await req.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        answered = [
            ev
            for ev in card.events
            if ev.event_type == EventType.DOCTOR_MESSAGE
            and ev.payload.get("direction") == "doctor"
            and ev.payload.get("topic_message_id") == anchor
        ]
        if not answered:
            return
        group_key = answered[0].payload.get("group_key")
        events = await req.get(EventWriter)
        await events.append(
            contact_id=contact_id,
            event_type=EventType.PARTNER_MESSAGES_SEEN,
            payload={
                "section": "doctor",
                "seen_event_ids": [ev.id for ev in answered],
            },
            created_by=ctx.telegram_id,
        )
        if group_key is not None:
            proposals = await ctx.container.get(ProposalPressSide)
            await proposals.record_relay_answered(int(group_key), answer_msg_id)
    except Exception:
        logger.exception(
            "inbox_answered_bookkeeping_failed",
            contact_id=contact_id,
            anchor=anchor,
        )


def _attached_files(ctx: ToolContext) -> list[tuple[str, str]]:
    """The dialog's LAST captured file, in the (file_id, kind) shape every
    dispatcher takes — or an empty list when the turn carried none.

    Media are CODE-supplied, never model args: the brain cannot invent a
    file_id, so a tool only ever forwards what the manager actually dropped.
    """
    if ctx.file_id is None:
        return []
    return [(ctx.file_id, "photo" if ctx.file_kind == "photo" else "document")]


# -- fix-2 C14/C22: the conversation stamps -----------------------------------
# Every conversation-message write names its performer and its file kinds, so
# the fold (`services/track_state/conversation_state.py`) reads a fact instead
# of inferring one. Both keys are ADDITIVE — old readers ignore them
# (database.md §20), and legacy rows keep the fold's inference chain.


async def _mark_conversation_read(
    events: EventWriter,
    reader: EventReader,
    *,
    contact_id: int,
    performer: str,
    telegram_id: int,
) -> None:
    """fix-2 C20: answering IS reading. The manager's own reply closes this
    performer's round, so her badge drops the moment she writes back — she
    never has to press [Прочитано] on a thread she just answered.

    Replaces the old per-item `PARTNER_MESSAGES_SEEN` bookkeeping: one thread
    is read all at once (ledger 8), so the watermark is the round's newest
    incoming id.
    """
    from apps.potential.services.track_state.conversation_state import (
        ConversationPerformer,
        compute_conversation_state,
    )

    conversation = compute_conversation_state(
        await reader.get_for_contact(contact_id)
    ).for_performer(ConversationPerformer(performer))
    up_to = max((i.event_id for i in conversation.items if i.incoming), default=0)
    if up_to == 0:
        return  # nothing incoming to read
    await events.append(
        contact_id=contact_id,
        event_type=EventType.CONVERSATION_READ,
        payload={"performer": performer, "up_to_event_id": up_to},
        created_by=telegram_id,
    )


def _performer_of_duty(duty: str) -> str:
    """The doctor thread a duty belongs to."""
    if duty == "donor_verdict":
        return ConversationPerformer.DOCTOR_2ND.value
    return ConversationPerformer.DOCTOR_1ST.value


def _performer_of_program(program: str) -> str:
    """The doctor thread a question's program belongs to — the donor family is
    the SECOND doctor's, everything else the first's (the same split
    `question_state._performer_of` has always used)."""
    if program in _DONOR_PROGRAMS and program not in _SURROGATE_PROGRAMS:
        return ConversationPerformer.DOCTOR_2ND.value
    return ConversationPerformer.DOCTOR_1ST.value


def _file_kinds_of(ctx: ToolContext) -> list[str]:
    """The kind of each file this write carries, same index as `file_ids`."""
    if ctx.file_id is None:
        return []
    return [ctx.file_kind or DEFAULT_FILE_KIND]


async def _run_deliver_to_doctor(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    """f7 §4.11: post the manager's message into the girl's DOCTOR topic —
    confirm-gated like deliver_to_topic; the girl + the captured file + the
    inbox reply anchor are CODE-supplied (ctx), never model args."""
    logger.info(
        "producer_tool_deliver_doctor_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    contact_id = ctx.contact_id
    if contact_id is None:
        return _error(ProducerMsg.NO_CONTACT_IN_CONTEXT)
    text_ru = str(args.get("text_ru", "") or "").strip()
    if not text_ru:
        return _error(ProducerMsg.TEXT_RU_REQUIRED)
    doctor_raw = args.get("doctor")
    if doctor_raw not in (1, 2):
        return _error(ProducerMsg.DOCTOR_BAD_ARG)
    duty = "surrogate_verdict" if doctor_raw == 1 else "donor_verdict"
    # STAGE POINT — every argument is validated; the post below is the side effect.
    if (staged := await _stage_or_refuse(ctx, "deliver_to_doctor", args)) is not None:
        return staged
    async with ctx.container() as req:
        managers = await req.get(ManagerAuthChecker)
        manager = await managers.get_by_telegram_id(ctx.telegram_id)
        name = manager.pseudonym if manager is not None else str(ctx.telegram_id)
        files = _attached_files(ctx)
        dispatcher = await req.get(DoctorDispatcher)
        try:
            posted = await dispatcher.deliver_manager_message(
                contact_id=contact_id,
                duty=duty,
                text_ru=text_ru,
                sender_name=name,
                files=files,
                reply_to_message_id=ctx.reply_to_message_id,
                sender_id=ctx.telegram_id,
            )
        except DoctorCaseNotFoundError:
            return _refuse(
                ctx,
                "deliver_doctor",
                contact_id,
                "no case for duty",
                reply=ProducerMsg.DOCTOR_NOT_REACHED,
            )
        # fix-4 §4.1: committed the moment the Telegram call returns.
        ctx.signals.deliver_committed = True
        ctx.signals.delivered_message_id = posted
        events = await req.get(EventWriter)
        await events.append(
            contact_id=contact_id,
            event_type=EventType.DOCTOR_MESSAGE,
            payload={
                "direction": "manager",
                "section": "doctor",
                "text_ru": text_ru,
                "sender_name": name,
                "file_ids": [ctx.file_id] if ctx.file_id else [],
                "file_kinds": _file_kinds_of(ctx),
                # fix-2 C14: the writer KNOWS the duty — stamp it so the
                # conversation fold never has to infer this row's thread.
                "performer": _performer_of_duty(duty),
                "topic_message_id": posted,
                "group_key": posted,
                "answers_topic_message_id": None,
                "dialog_id": ctx.signals.dialog_id,
            },
            created_by=ctx.telegram_id,
        )
        # C20: her reply IS the read — the round closes without a button press.
        await _mark_conversation_read(
            events,
            await req.get(EventReader),
            contact_id=contact_id,
            performer=_performer_of_duty(duty),
            telegram_id=ctx.telegram_id,
        )
        if ctx.reply_to_message_id is not None:
            # f7 §4.9-4: answered counts as seen — close the inbox item this
            # reply answers, and stamp the relay row when the item was born of
            # a doctor relay (its group_key IS the proposal row id).
            await _close_answered_inbox_item(
                req,
                ctx,
                contact_id=contact_id,
                anchor=ctx.reply_to_message_id,
                answer_msg_id=posted,
            )
    logger.info(
        "producer_tool_deliver_doctor_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        duty=duty,
        topic_message_id=posted,
    )
    return _text(ProducerMsg.delivered(posted))


_ASK_DOCTOR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text_ru": {
            "type": "string",
            "description": "the question to the doctor, Russian",
        },
        "text_uz": {
            "type": "string",
            "description": "the card mirror of the question, Uzbek",
        },
        "program": {
            "enum": _PROGRAMS,
            "description": "which program the ask concerns — REQUIRED",
        },
        "kind": {
            "enum": ["pre_entry", "repeat_entry", "other"],
            "description": "what gets recorded from the answer",
        },
        "repeat_source": {
            "enum": ["history", "manager"],
            "description": (
                "repeat_entry only: completed program seen in HISTORY, or the "
                "manager's word with nothing on record"
            ),
        },
        "repeat_birth": {
            "type": "string",
            "description": "repeat_entry only: when she gave birth, YYYY-MM",
        },
        "repeat_cesarean": {
            "type": "boolean",
            "description": "repeat_entry only: was it a cesarean",
        },
    },
    "required": ["text_ru", "text_uz", "program", "kind"],
}

_ASK_KINDS = ("pre_entry", "repeat_entry", "other")
_REPEAT_BIRTH_RE = re.compile(r"^\d{4}-\d{2}$")


def _repeat_facts(args: dict[str, Any]) -> dict[str, Any] | None:
    """The three mandatory repeat-entry facts (§4.18-C1) — source, birth,
    cesarean — or None when any is missing: a repeat ask without them wastes
    the doctor's turn."""
    source = args.get("repeat_source")
    birth = str(args.get("repeat_birth") or "")
    cesarean = args.get("repeat_cesarean")
    if (
        source not in ("history", "manager")
        or not _REPEAT_BIRTH_RE.match(birth)
        or not isinstance(cesarean, bool)
    ):
        return None
    return {"source": source, "birth": birth, "cesarean": cesarean}


class _AskArgs(NamedTuple):
    """The validated `ask_doctor` arguments (parsing split out of the runner)."""

    text_ru: str
    text_uz: str
    program: str
    kind: str
    repeat: dict[str, Any] | None


def _parse_ask_args(args: dict[str, Any]) -> _AskArgs | ToolResult:
    """Validate the model's `ask_doctor` args, or the error text naming the one
    thing that is missing (the brain re-asks for exactly that)."""
    text_ru = str(args.get("text_ru", "") or "").strip()
    text_uz = str(args.get("text_uz", "") or "").strip()
    if not text_ru:
        return _error(ProducerMsg.TEXT_RU_REQUIRED)
    if not text_uz:
        return _error(ProducerMsg.TEXT_UZ_REQUIRED)
    program = str(args.get("program", "") or "")
    if program not in _PROGRAMS:
        return _error(ProducerMsg.unknown_program(program, _PROGRAMS))
    kind = str(args.get("kind", "") or "")
    if kind not in _ASK_KINDS:
        return _error(ProducerMsg.ask_kind_unknown(kind, list(_ASK_KINDS)))
    repeat = None
    if kind == "repeat_entry":
        repeat = _repeat_facts(args)
        if repeat is None:
            return _error(ProducerMsg.REPEAT_FACTS_REQUIRED)
    return _AskArgs(text_ru, text_uz, program, kind, repeat)


async def _run_ask_doctor(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    """f9 §4.1: the manager's doctor-bound question about the girl — with or
    without lab workup (fix-5 T13: when she HAS submissions by ask time, the
    package carries them ALL + the prior verdict verbatim; none → card +
    passport only). Her first question births her doctor topic (§4.3). Its one
    belt — the age/program gates — runs in CODE, before the doctor is bothered
    (item 4); change 16 item 8 retired the one-open-question belt for the
    doctors, so a follow-up rides through and appends on his line."""
    logger.info(
        "producer_tool_ask_doctor_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    if (refusal := _no_contact(ctx, "ask_doctor")) is not None:
        return refusal
    contact_id = ctx.contact_id
    assert contact_id is not None  # narrowed by _no_contact
    parsed = _parse_ask_args(args)
    if not isinstance(parsed, _AskArgs):
        return parsed
    text_ru, text_uz, program, kind, repeat = parsed
    async with ctx.container() as req:
        fetcher = await req.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        # Change 16 item 8 (owner 2026-07-29): the ONE-open-question belt is GONE
        # for the doctors. A follow-up asked while he is silent now APPENDS into
        # the open question's accordion on her card (`QuestionState.pending_*`),
        # so the performer still owns one line. The refusal only pushed the
        # manager into correspondence, where the answer landed in the thread —
        # the split change 16 exists to remove. The LAB keeps its own belt: its
        # card line is per-question, not per-round.
        # Belt 2 (item 4): the age/program gates answer in code, instantly.
        passports = await req.get(PassportRepository)
        row = await passports.latest_for_contact(contact_id)
        block = _program_gate(
            program, row.dob if row else None, card.contact.age, card.events
        )
        if block is not None:
            return _refuse(ctx, "ask_doctor", contact_id, block)
        # STAGE POINT — the age/program gate has passed; the doctor is not
        # bothered until the press.
        if (staged := await _stage_or_refuse(ctx, "ask_doctor", args)) is not None:
            return staged
        managers = await req.get(ManagerAuthChecker)
        manager = await managers.get_by_telegram_id(ctx.telegram_id)
        name = manager.pseudonym if manager is not None else str(ctx.telegram_id)
        files = _attached_files(ctx)
        dispatcher = await req.get(DoctorDispatcher)
        # F2-68 case-1: her analyses ride along when she has them. The package
        # is read through the SAME service case-3 forwards with, so a scout ask
        # and a decided transition can never show the doctor different things.
        dispatch_service = await req.get(DoctorDispatchService)
        send_id, supplement = await dispatch_service.question_package(contact_id)
        # A mis-seeded registry is a BUG, not a manager-facing refusal — it
        # rides the mcp_tool_crashed choke point.
        posted = await dispatcher.ask_question(
            QuestionAsk(
                contact_id=contact_id,
                program=program,  # type: ignore[arg-type]
                text_ru=text_ru,
                sender_name=name,
                sender_id=ctx.telegram_id,
                girl_name=card.contact.name or "",
                manager=name,
                passport_file_id=row.telegram_file_id if row else None,
                files=files,
                send_id=send_id,
                supplement=supplement,
            )
        )
        ctx.signals.deliver_committed = True
        ctx.signals.delivered_message_id = posted
        events = await req.get(EventWriter)
        await events.append(
            contact_id=contact_id,
            event_type=EventType.DOCTOR_MESSAGE,
            payload={
                "direction": "manager",
                "section": "doctor",
                "text_ru": text_ru,
                "text_uz": text_uz,
                "sender_name": name,
                "file_ids": [ctx.file_id] if ctx.file_id else [],
                "file_kinds": _file_kinds_of(ctx),
                # fix-2 C14: stamped from the same program the question carries.
                "performer": _performer_of_program(program),
                "topic_message_id": posted,
                "group_key": posted,
                "answers_topic_message_id": None,
                "dialog_id": ctx.signals.dialog_id,
                "question": {"kind": kind, "program": program, "repeat": repeat},
            },
            created_by=ctx.telegram_id,
        )
        # C20: her reply IS the read.
        await _mark_conversation_read(
            events,
            await req.get(EventReader),
            contact_id=contact_id,
            performer=_performer_of_program(program),
            telegram_id=ctx.telegram_id,
        )
    logger.info(
        "producer_tool_ask_doctor_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        program=program,
        kind=kind,
        topic_message_id=posted,
    )
    return _text(ProducerMsg.question_sent(posted))


def _latest_send_target(card: Any) -> tuple[int | None, int | None]:
    """(send_id, lab_id) — the ACTIVE send first, else the newest SENT_TO_LAB
    payload (a question may follow a closed round)."""
    state = card.analyses
    if state.kind is TrackBStageKind.ACTIVE and state.send_id is not None:
        prev = _newest_send_payload(card.events, state.send_id)
        if prev is not None:
            return state.send_id, int(prev["lab_id"])
    newest: dict[str, Any] | None = None
    for ev in card.events:
        if ev.event_type == EventType.SENT_TO_LAB:
            newest = ev.payload
    if newest is not None and newest.get("send_id") and newest.get("lab_id"):
        return int(newest["send_id"]), int(newest["lab_id"])
    return None, None


_ASK_LAB_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text_ru": {
            "type": "string",
            "description": "the question to the lab, Russian (the card mirror)",
        },
        "text_uz": {
            "type": "string",
            "description": "the question as the LAB reads it, Uzbek",
        },
    },
    "required": ["text_ru", "text_uz"],
}

# The lab has no program family and no admission ruling, so its ask carries the
# single neutral kind the fold needs to recognise it as a formal question.
_LAB_ASK_QUESTION: dict[str, Any] = {"kind": "other", "performer": "lab"}


class _LabAskArgs(NamedTuple):
    """The validated `ask_lab` arguments (parsing split out of the runner)."""

    text_ru: str
    text_uz: str


def _parse_lab_ask_args(args: dict[str, Any]) -> _LabAskArgs | ToolResult:
    """Validate the model's `ask_lab` args, or the error text naming the one
    thing that is wrong (the brain re-asks for exactly that)."""
    text_ru = str(args.get("text_ru", "") or "").strip()
    text_uz = str(args.get("text_uz", "") or "").strip()
    if not text_ru:
        return _error(ProducerMsg.TEXT_RU_REQUIRED)
    if not text_uz:
        return _error(ProducerMsg.TEXT_UZ_REQUIRED)
    return _LabAskArgs(text_ru, text_uz)


class _LabPost(NamedTuple):
    """What a completed post into a lab topic leaves behind for the event."""

    topic_message_id: int
    lab_id: int
    sender_name: str
    file_ids: list[str]


async def _deliver_into_lab_topic(
    req: AsyncContainer,
    ctx: ToolContext,
    *,
    tool: str,
    contact_id: int | None,
    lab_id: int | None,
    send_id: int | None,
    text_uz: str,
) -> _LabPost | ToolResult:
    """Post the manager's words into a lab topic — the ONE body `deliver` and
    `ask_lab` share (T12; they differ only in the event they then write).

    Returns the refusal when she has no live send: fix-3 §4.19 (owner) — her
    topic is BORN with the dispatch, so before it there is nowhere to write.
    The General thread is board-only and is not a fallback.
    """
    if send_id is None or lab_id is None:
        return _refuse(
            ctx,
            tool,
            contact_id,
            "not dispatched yet",
            reply=ProducerMsg.NOT_DISPATCHED_YET,
        )
    managers = await req.get(ManagerAuthChecker)
    manager = await managers.get_by_telegram_id(ctx.telegram_id)
    name = manager.pseudonym if manager is not None else str(ctx.telegram_id)
    files = _attached_files(ctx)
    dispatcher = await req.get(LabDispatcher)
    try:
        topic_message_id = await dispatcher.deliver(
            lab_id=lab_id,
            send_id=send_id,
            text_uz=compose_relayed_speech(SpeakerRole.MANAGER, name, text_uz),
            files=files,
            sender_id=ctx.telegram_id,
        )
    except LabChannelClosedError:
        # lab-one §4.4: her round closed (its topic may well still exist —
        # closing no longer sweeps it, T43). The lab
        # side raises BEFORE it would rebuild, so nothing was posted and no
        # event is written — this refusal is the whole effect.
        return _refuse(
            ctx,
            tool,
            contact_id,
            "lab channel closed",
            reply=ProducerMsg.LAB_CHANNEL_CLOSED,
        )
    # fix-4 §4.1: the delivery is COMMITTED the moment the Telegram call
    # returns — record the code-set truth BEFORE the event append (an append
    # crash must not turn a real delivery into a failure banner; same principle
    # as brain_dialog_success_render_failed).
    ctx.signals.deliver_committed = True
    return _LabPost(topic_message_id, lab_id, name, [f for f, _k in files])


async def _run_ask_lab(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    """T12 (design §4.5 Track B): the manager's FORMAL question to the lab.

    Both land in the SAME conversation the manager sees as one thread (fix-2
    §4.7 — the untracked delivery kind is gone); the difference is only that
    this one is ANSWERABLE: it writes the `question` payload, so the card
    TRACKS it until the lab replies (the shipped reply resolution stamps
    `reply_to_event_id`, which is what the fold reads).

    Unlike `ask_doctor` there are no age/program gates: those decide ADMISSION,
    and a tube is not an admission question.
    """
    logger.info(
        "producer_tool_ask_lab_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    parsed = _parse_lab_ask_args(args)
    if not isinstance(parsed, _LabAskArgs):
        return parsed
    text_ru, text_uz = parsed
    if (refusal := _no_contact(ctx, "ask_lab")) is not None:
        return refusal
    assert ctx.contact_id is not None  # narrowed by _no_contact
    contact_id = ctx.contact_id
    async with ctx.container() as req:
        lab_id: int | None = None
        fetcher = await req.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        # The belt is PER-PERFORMER: an open question to a DOCTOR says
        # nothing about the lab, and blocking one on the other is exactly
        # the single-anchor bug the T10 fold retired.
        open_at_lab = compute_question_state(card.events).for_performer(
            QuestionPerformer.LAB
        )
        if open_at_lab.kind is QuestionStateKind.OPEN:
            return _refuse(
                ctx, "ask_lab", contact_id, ProducerMsg.LAB_QUESTION_ALREADY_OPEN
            )
        send_id, send_lab_id = _latest_send_target(card)
        if send_lab_id is not None:
            lab_id = send_lab_id
        # STAGE POINT — the per-performer belt has passed and the target is
        # resolved; the lab hears nothing until the press.
        if (staged := await _stage_or_refuse(ctx, "ask_lab", args)) is not None:
            return staged
        posted = await _deliver_into_lab_topic(
            req,
            ctx,
            tool="ask_lab",
            contact_id=contact_id,
            lab_id=lab_id,
            send_id=send_id,
            text_uz=text_uz,
        )
        if not isinstance(posted, _LabPost):
            return posted
        topic_message_id, lab_id, name, file_ids = posted
        ctx.signals.delivered_message_id = topic_message_id
        # Send-then-record (the repo-wide deliver precedent): a crash in THIS
        # append leaves the lab already asked but the ask un-belted — the
        # retry the manager is told to make can post a duplicate. Known
        # trade-off; a repeat «the lab got it twice» report is this window.
        events = await req.get(EventWriter)
        await events.append(
            contact_id=contact_id,
            event_type=EventType.LAB_MESSAGE,
            payload={
                "dialog_id": ctx.signals.dialog_id,
                "direction": "manager",
                "section": "analyses",
                "send_id": send_id,
                "lab_id": lab_id,
                # fix-2 C14/C22: the lab lane needs no inference.
                "performer": ConversationPerformer.LAB.value,
                "file_kinds": _file_kinds_of(ctx),
                "text_ru": text_ru,
                "text_uz": text_uz,
                "sender_name": name,
                "file_ids": file_ids,
                "topic_message_id": topic_message_id,
                "question": dict(_LAB_ASK_QUESTION),
            },
            created_by=ctx.telegram_id,
        )
    logger.info(
        "producer_tool_ask_lab_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        lab_id=lab_id,
        send_id=send_id,
        topic_message_id=topic_message_id,
    )
    return _text(ProducerMsg.question_sent(topic_message_id))


async def _run_deliver_to_topic(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    logger.info(
        "producer_tool_deliver_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    text_uz = str(args.get("text_uz", "") or "")
    if not text_uz.strip():
        return _error(ProducerMsg.TEXT_UZ_REQUIRED)
    # fix-3 §4.19: ONE destination — the girl's own topic. The General thread is
    # board-only, so a message has nowhere else to go and her id is CODE-supplied.
    if (refusal := _no_contact(ctx, "deliver")) is not None:
        return refusal
    assert ctx.contact_id is not None  # narrowed by _no_contact
    contact_id = ctx.contact_id
    async with ctx.container() as req:
        lab_id: int | None = None
        fetcher = await req.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        send_id, send_lab_id = _latest_send_target(card)
        if send_lab_id is not None:
            lab_id = send_lab_id
        # STAGE POINT — arguments checked and the target resolved; nothing is
        # posted until the press.
        if (
            staged := await _stage_or_refuse(ctx, "deliver_to_topic", args)
        ) is not None:
            return staged
        posted = await _deliver_into_lab_topic(
            req,
            ctx,
            tool="deliver",
            contact_id=contact_id,
            lab_id=lab_id,
            send_id=send_id,
            text_uz=text_uz,
        )
        if not isinstance(posted, _LabPost):
            return posted
        topic_message_id, lab_id, _name, file_ids = posted
        events = await req.get(EventWriter)
        await events.append(
            contact_id=contact_id,
            event_type=EventType.LAB_MESSAGE,
            payload={
                "dialog_id": ctx.signals.dialog_id,  # ф2 two-way link
                "direction": "manager",
                "section": "analyses",
                "send_id": send_id,
                "lab_id": lab_id,
                # fix-2 C14/C22: the lab lane needs no inference.
                "performer": ConversationPerformer.LAB.value,
                "file_kinds": _file_kinds_of(ctx),
                "text_uz": text_uz,
                "text_ru": str(args.get("text_ru", "") or ""),
                "file_ids": file_ids,
                # C12: the posted topic message id — the lab's native
                # reply resolves the Q↔A pair through it.
                "topic_message_id": topic_message_id,
            },
            created_by=ctx.telegram_id,
        )
    logger.info(
        "producer_tool_deliver_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        lab_id=lab_id,
        send_id=send_id,
        topic_message_id=topic_message_id,
    )
    return _text(ProducerMsg.delivered(topic_message_id))


async def _run_search_identity(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    logger.info(
        "producer_tool_search_identity_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    if (refusal := _no_contact(ctx, "search_identity")) is not None:
        return refusal
    assert ctx.contact_id is not None  # narrowed by _no_contact
    contact_id = ctx.contact_id
    try:
        passport_no = str(args["passport_no"])
    except KeyError:
        return _error(ProducerMsg.SEARCH_BAD_ARGS)
    dob = _parse_date(args.get("dob"))
    if args.get("dob") and dob is None:
        # Same strictness as link_by_passport — a silently-dropped dob arm
        # can turn a real duplicate into "no matches" with zero trace.
        return _error(ProducerMsg.DOB_ISO)
    async with ctx.container() as req:
        # fix-3 §4.2: the CODE supplies her phone numbers — the model never
        # passes them (a model-typed phone dropped the real duplicate live).
        fetcher = await req.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        service = await req.get(IdentitySearchService)
        found = await service.search(
            passport_no=passport_no,
            dob=dob,
            phones=[p.phone for p in card.phones],
            exclude_contact_id=contact_id,
        )
    logger.info(
        "producer_tool_search_identity_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        found=len(found),
    )
    if not found:
        return _text(ProducerMsg.NO_MATCHES)
    # C13: every returned match's passport photo id joins the [[PHOTO:]]
    # whitelist through ToolSignals — the engine persists them to the FSM.
    for c in found:
        if c.passport_file_id and c.passport_file_id not in (
            ctx.signals.photo_file_ids
        ):
            ctx.signals.photo_file_ids.append(c.passport_file_id)
    payload = [
        {**asdict(c), "dob": c.dob.isoformat() if c.dob else None} for c in found
    ]
    return _text(json.dumps(payload, ensure_ascii=False))


async def _run_confront_identity(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    """queue №3 / C21: the code POSTS the confrontation; the brain only calls.

    The candidate list is re-derived here from the passport № rather than taken
    from the model, for the same reason her phones are (fix-3 §4.2): a
    model-supplied list can silently drop the girl that matters. Every listed
    candidate is marked PENDING at post time, which is what makes the question
    visible to the producer's STATE on every later turn (C19 (b)).

    The brain says NOTHING on this turn — the message it would have composed is
    exactly what this replaces.
    """
    logger.info(
        "producer_tool_confront_identity_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    # Imported HERE, not at module scope: this module is imported BY the
    # feature package's dialog handler, so reaching into `features/…/render`
    # at import time closes a cycle (the same reason `_build_card_body`
    # imports `track_line` inside its body).
    from apps.potential.features.potential_pipeline.render.identity_confrontation import (  # noqa: E501
        ConfrontationCandidate,
        build_identity_confrontation,
    )

    if (refusal := _no_contact(ctx, "confront_identity")) is not None:
        return refusal
    assert ctx.contact_id is not None  # narrowed by _no_contact
    contact_id = ctx.contact_id
    try:
        passport_no = str(args["passport_no"])
        passport_name = str(args["passport_name"])
    except KeyError:
        return _error(ProducerMsg.SEARCH_BAD_ARGS)
    dob = _parse_date(args.get("dob"))
    if args.get("dob") and dob is None:
        return _error(ProducerMsg.DOB_ISO)
    async with ctx.container() as req:
        fetcher = await req.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        found = await (await req.get(IdentitySearchService)).search(
            passport_no=passport_no,
            dob=dob,
            phones=[p.phone for p in card.phones],
            exclude_contact_id=contact_id,
        )
        if not found:
            return _text(ProducerMsg.NO_MATCHES)
        candidates = [
            ConfrontationCandidate(
                number=i,
                contact_id=c.contact_id,
                name=c.name,
                matched_on=c.matched_on,
                matched_phone=c.matched_phone,
                dob=c.dob,
                # T4's rule at the block boundary: `InputRichBlockPhoto` takes an
                # `InputMediaPhoto`, so a passport stored under a DOCUMENT id may
                # never ride it — that candidate simply shows no picture.
                photo_file_id=(
                    c.passport_file_id
                    if c.passport_file_id
                    and resolve_kind(c.passport_file_id, stored_kind=None, mime=None)
                    == "photo"
                    else None
                ),
            )
            for i, c in enumerate(found, start=1)
        ]
        message, keyboard = build_identity_confrontation(
            passport_name=passport_name, candidates=candidates
        )
        answers = await req.get(IdentityAnswerService)
        # PENDING first: if the send fails, the question is still on the record
        # and the STATE line still blocks — the opposite order could lose it.
        await answers.mark_pending(
            contact_id=contact_id,
            candidates=[(c.contact_id, c.matched_on) for c in candidates],
            created_by=ctx.telegram_id,
            dialog_id=ctx.signals.dialog_id,  # ф2 two-way link
        )
    sent = await ctx.bot.send_rich_message(
        chat_id=ctx.telegram_id,
        rich_message=message,
        reply_markup=keyboard,
        # queue №9: the message REPLIES to the passport that triggered it, and
        # the CODE sets that — never the brain.
        reply_parameters=(
            ReplyParameters(
                message_id=ctx.reply_to_message_id, allow_sending_without_reply=True
            )
            if ctx.reply_to_message_id is not None
            else None
        ),
    )
    # The tool already delivered a user-visible message, so the handler must
    # not add a duplicate text reply (§11.2).
    ctx.signals.delivered_message_id = sent.message_id
    logger.info(
        "producer_tool_confront_identity_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        candidates=len(candidates),
        message_id=sent.message_id,
    )
    return _text(ProducerMsg.CONFRONTATION_POSTED)


async def _run_record_identity_answer(
    args: dict[str, Any], ctx: ToolContext
) -> ToolResult:
    logger.info(
        "producer_tool_record_identity_answer_started",
        manager_id=ctx.telegram_id,
        contact_id=ctx.contact_id,
        args=args,
    )
    # fix-3 §4.3: NOT confirm-gated — the manager's answer in the dialog IS
    # the fact; the confirm gate is exactly what lost it live (Z1.4).
    if (refusal := _no_contact(ctx, "record_identity_answer")) is not None:
        return refusal
    assert ctx.contact_id is not None  # narrowed by _no_contact
    contact_id = ctx.contact_id
    try:
        other_contact_id = int(args["other_contact_id"])
    except (KeyError, ValueError, TypeError):
        return _error(ProducerMsg.IDENTITY_IDS_INT)
    answer = str(args.get("answer"))
    if answer not in ("refuted", "pending"):
        return _error(ProducerMsg.IDENTITY_ANSWER_INVALID)
    matched_on = [str(k) for k in args.get("matched_on") or []]
    event_type = (
        EventType.IDENTITY_REFUTED
        if answer == "refuted"
        else EventType.IDENTITY_CHECK_PENDING
    )
    async with ctx.container() as req:
        events = await req.get(EventWriter)
        await events.append(
            contact_id=contact_id,
            event_type=event_type,
            payload={
                "dialog_id": ctx.signals.dialog_id,  # ф2 two-way link
                "other_contact_id": other_contact_id,
                "matched_on": matched_on,
            },
            created_by=ctx.telegram_id,
        )
    logger.info(
        "producer_tool_record_identity_answer_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        other_contact_id=other_contact_id,
        answer=answer,
    )
    return _text(
        ProducerMsg.IDENTITY_REFUTED_RECORDED
        if answer == "refuted"
        else ProducerMsg.IDENTITY_RECORDED
    )


# The ✅ press executes staged actions through THIS map — never a registry
# lookup by string at press time, so what a press can run is fixed at import
# (fix-3 §4.6). Keys are the staged tool names; the bodies are the same ones the
# brain calls, re-run with `confirmed=True`.
PRODUCER_TOOL_RUNNERS: Final[dict[str, ToolRun]] = {
    "link_by_passport": _run_link_by_passport,
    "send_to_lab": _run_send_to_lab,
    "reschedule_send": _run_reschedule_send,
    "close_send": _run_close_send,
    "set_switch_program": _run_set_switch_program,
    "ask_lab": _run_ask_lab,
    "deliver_to_topic": _run_deliver_to_topic,
    "ask_doctor": _run_ask_doctor,
    "deliver_to_doctor": _run_deliver_to_doctor,
}

# Execution ORDER at the press, pinned in code (grill §5.10: the brain's staging
# order is advisory — a send composed before its passport must still run after
# it). Equal ranks keep the brain's order (a stable sort).
PRESS_PRECEDENCE: Final[dict[str, int]] = {
    "link_by_passport": 0,  # the passport the rest resolves
    "set_switch_program": 1,  # the program a send is dispatched under
    "send_to_lab": 2,  # state writes
    "reschedule_send": 2,
    "close_send": 2,
    "ask_lab": 3,  # delivery class — always last
    "deliver_to_topic": 3,
    "ask_doctor": 3,
    "deliver_to_doctor": 3,
}

# Whose ACTION is a group post on the 20/min GroupSender budget: these run in
# ONE supervised background task after the card is redrawn, so the press never
# waits on a queue (design §4.6 sync/async split). Everything else commits
# synchronously — DB milliseconds, with its own Telegram half already behind.
DELIVERY_TOOLS: Final[frozenset[str]] = frozenset(
    {"ask_lab", "deliver_to_topic", "ask_doctor", "deliver_to_doctor"}
)


def register() -> None:
    existing = {t.name for t in all_tools()}
    manager_surface = frozenset({Surface.MANAGER_ANALYSES})
    tools = (
        AssistantTool(
            name="search_identity",
            description=(
                "Search for an existing girl with the same passport №, date of "
                "birth or phone (incl. the archive) — her phone numbers are "
                "supplied by the code, you never pass them. REQUIRED after "
                "every successful passport read, BEFORE the confirm. Read-only."
            ),
            input_schema=_SEARCH_SCHEMA,
            roles=frozenset(),
            run=_run_search_identity,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="confront_identity",
            description=(
                "Show the manager the girls that look like the same person, as "
                "ONE message with numbered buttons. Call it right after "
                "search_identity returns a non-exact match, and then say NOTHING "
                "that turn — the code posts the message and she answers by "
                "pressing a number or «✖️ Совпадений нет». The code re-runs the "
                "search itself, so you pass only what you read on the passport."
            ),
            input_schema=_CONFRONT_SCHEMA,
            roles=frozenset(),
            run=_run_confront_identity,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="record_identity_answer",
            description=(
                "The manager answered the same-girl confrontation: `refuted` = "
                "«нет, другая» (recorded immediately — the pair is never "
                "re-asked), `pending` = «подожди/уточню» (the card shows ⚠️ жду "
                "ответа). Call the MOMENT she answers — no confirm needed."
            ),
            input_schema=_ANSWER_SCHEMA,
            roles=frozenset(),
            run=_run_record_identity_answer,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="link_by_passport",
            description=(
                "Save the read passport for this girl: inserts the passport row, "
                "updates her name + date of birth and stores the expiry date. "
                "Pass linked_contact_id (+ matched_on, confidence, "
                "confirmed_same_name) when the identity ladder found the same "
                "person. Stage it on the compose turn, BEFORE send_to_lab — the "
                "✅ press commits both in order."
            ),
            input_schema=_LINK_SCHEMA,
            roles=frozenset(),
            run=_run_link_by_passport,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="send_to_lab",
            description=(
                "Dispatch the girl to a lab: creates the lab send (her card "
                "appears on the lab board) and records the SENT_TO_LAB event. "
                "Code verifies: no active analyses stage, donor age, the lab is "
                "active. A 'refused: …' answer is a normal result — relay it."
            ),
            input_schema=_SEND_SCHEMA,
            roles=frozenset(),
            run=_run_send_to_lab,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="reschedule_send",
            description=(
                "Move the girl's ACTIVE lab visit to a new date: cancels the "
                "old send and creates a new one at the same lab/program with "
                "the same passport. Use for «перенесла» on an active 🧪 stage. "
                "A 'refused: …' answer is a normal result — relay it."
            ),
            input_schema=_RESCHEDULE_SCHEMA,
            roles=frozenset(),
            run=_run_reschedule_send,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="close_send",
            description=(
                "Close the analyses stage with the manager's REASON (both "
                "languages required): cancels a live send and records the "
                "reasoned no-show. Also resolves a 🔴 lab no-show into the "
                "standard ❌. A new visit later = a plain send_to_lab retake."
            ),
            input_schema=_CLOSE_SCHEMA,
            roles=frozenset(),
            run=_run_close_send,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="ask_doctor",
            description=(
                "Ask the girl's DOCTOR a question (repeat entry, pre-entry "
                "health, program asks) — before OR after lab workup: when she "
                "has submissions, they ride along with the prior verdict. The "
                "girl must be open in the dialog; her first question creates "
                "her doctor topic. A follow-up while he is silent joins the "
                "question already open on his line — never refused. Code "
                "verifies the age gates and the repeat facts. Use after the "
                "✅ confirm."
            ),
            input_schema=_ASK_DOCTOR_SCHEMA,
            roles=frozenset(),
            run=_run_ask_doctor,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="ask_lab",
            description=(
                "Ask the LAB a question that needs an ANSWER (which tube, is "
                "the sample usable, when is the result ready). Unlike "
                "deliver_to_topic this one is tracked: the girl's card grows a "
                "🧪 question line until the lab replies. It goes into HER "
                "topic, which exists only once she is dispatched — before that "
                "the tool refuses. Use after the ✅ confirm."
            ),
            input_schema=_ASK_LAB_SCHEMA,
            roles=frozenset(),
            run=_run_ask_lab,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="deliver_to_doctor",
            description=(
                "Post the manager's message/question into the girl's DOCTOR "
                "topic as a named message: doctor=1 for treatment/surrogacy "
                "themes, doctor=2 for donor/follicles. Use after the ✅ "
                "confirm. The last dropped file rides along automatically."
            ),
            input_schema=_DELIVER_DOCTOR_SCHEMA,
            roles=frozenset(),
            run=_run_deliver_to_doctor,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="deliver_to_topic",
            description=(
                "Post a message/question into the GIRL'S lab topic in Uzbek. "
                "Her topic exists only once she is dispatched to a lab — "
                "before that the tool refuses. Use after the ✅ confirm. The "
                "last dropped file rides along automatically."
            ),
            input_schema=_DELIVER_SCHEMA,
            roles=frozenset(),
            run=_run_deliver_to_topic,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="set_switch_program",
            description=(
                "Set or switch the girl's program (surrogate / surrogate_donor / "
                "donor). Code blocks donor programs when her age exceeds the "
                "limit (passport DOB first, else anketa age)."
            ),
            input_schema=_PROGRAM_SCHEMA,
            roles=frozenset(),
            run=_run_set_switch_program,
            surfaces=manager_surface,
        ),
    )
    for tool in tools:
        if tool.name not in existing:
            register_tool(tool)


register()
