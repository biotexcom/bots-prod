"""`record_decision` — the observer's non-verdict decision hand (f7 §4.6).

DOCTOR_OPERATOR; callable the moment a rights holder pronounces (the ✅-press
gate retired 2026-08-17 with the no-button rework — the cited-author rights
check is the whole authorization). Two kinds beyond pre_entry: `repeat_entry`
(the she-may-try-again ruling: yes / no / when+ISO date) and `program_switch`
(motivation REQUIRED — policy B). Rights: the CITED author resolved through
`ctx.speakers` (B1 — code's word, never the model's) against the full decision
matrix — a nurse's repeat-entry ruling COUNTS in group 1; she may never switch
a program. The doctor-driven donor-try flow retired at fix-5 (F2-68 case-3 —
a donor question never crosses to the wrong-program doctor now); this tool is
for manager-decided program switches.
"""

from __future__ import annotations

from datetime import date
from typing import Any, cast, get_args

import structlog

from apps.doctor.config import DoctorRegistry
from apps.doctor.mcp_tools import _check_seam, _error, _text
from apps.doctor.models.enums import DoctorDutyKind
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from apps.doctor.services.decision_rights import DecisionKind, resolve_voiced_actor
from libs.core.errors import ContactNotFoundError
from libs.doctor_link import CandidateDoctorSink, PreEntryAnswer, PreEntryRuling
from libs.lab_link import LabLinkProgram
from libs.llm.mcp.registry import (
    AssistantTool,
    MessageId,
    ToolContext,
    ToolResult,
    all_tools,
    register_tool,
)
from libs.models.enums import Surface
from libs.repositories.protocols import ContactByIdReader

logger = structlog.get_logger(__name__)

_PROGRAMS: tuple[str, ...] = get_args(LabLinkProgram.__value__)
_ANSWERS = ("yes", "no", "when")
# f9 §4.5 item 8: a pre-entry ruling is a plain yes/no (a month or a condition
# rides alongside it, never as its own answer value).
_PRE_ENTRY_ANSWERS = ("yes", "no")
_RECORDABLE_KINDS = ("repeat_entry", "program_switch", "pre_entry")

_DECISION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {
            "type": "string",
            "enum": ["repeat_entry", "program_switch", "pre_entry"],
            "description": "which decision is being recorded",
        },
        "authorized_by_message_id": {
            "type": "integer",
            "description": (
                "the #id tag of the INPUT line where the rights holder "
                "pronounced the final decision — never invent it"
            ),
        },
        "answer": {
            "type": "string",
            "enum": list(_ANSWERS),
            "description": "repeat_entry / pre_entry: the ruling",
        },
        "when_date": {
            "type": "string",
            "description": "repeat_entry answer='when' only: ISO date YYYY-MM-DD",
        },
        "note": {
            "type": "string",
            "description": "repeat_entry only: the ruling's verbatim, optional",
        },
        "program": {
            "type": "string",
            "enum": list(_PROGRAMS),
            "description": (
                "pre_entry: the asked program / program_switch: the target"
            ),
        },
        "motivation": {
            "type": "string",
            "description": (
                "program_switch: WHY — REQUIRED / pre_entry answer='no': the "
                "deny reason — REQUIRED"
            ),
        },
        "condition": {
            "type": "string",
            "description": "pre_entry answer='yes' only: the voiced condition",
        },
        "full_ru": {
            "type": "string",
            "description": (
                "the question+answer pair for the manager card expandable, Russian"
            ),
        },
        "full_uz": {
            "type": "string",
            "description": "the same pair in Uzbek",
        },
    },
    "required": ["kind", "authorized_by_message_id"],
}


def _refuse(reason: str, text: str, ctx: ToolContext) -> ToolResult:
    logger.info(
        "observer_tool_refused",
        tool="record_decision",
        reason=reason,
        case_id=ctx.case_id,
        manager_id=ctx.telegram_id,
    )
    return _error(text)


async def _cited_actor(
    ctx: ToolContext, kind: DecisionKind, args: dict[str, Any]
) -> tuple[int, Any] | ToolResult:
    """B1: resolve the cited author's id, then his right for THIS kind."""
    mid = args.get("authorized_by_message_id")
    author_id = (
        ctx.speakers.get(MessageId(mid))
        if ctx.speakers is not None
        and isinstance(mid, int)
        and not isinstance(mid, bool)
        else None
    )
    if author_id is None:
        return _refuse(
            "uncited author",
            "refused: cite the #id of the message that authorized the decision — "
            "the [HH:MM #id] tag of the line where the rights holder pronounced it",
            ctx,
        )
    assert ctx.case_id is not None
    case_repo = await ctx.container.get(DoctorCaseRepository)
    case = await case_repo.get(ctx.case_id)
    if case is None:
        logger.error("observer_tool_case_gone", tool="record_decision")
        return _error("error: the doctor case no longer exists (developers notified)")
    registry = await ctx.container.get(DoctorRegistry)
    row = (
        registry.duty_for(case.doctor_id, case.group_db_id)
        if case.group_db_id is not None
        else None
    ) or registry.duty_row_for_doctor(case.doctor_id)
    if row is None:
        logger.error("observer_tool_no_duty", case_id=case.id)
        return _error(
            "error: registry mis-seed — the case's doctor holds no duty "
            "(developers notified)"
        )
    reg_repo = await ctx.container.get(DoctorRegistryRepository)
    duty = (
        row.duty.value
        if row.duty is not DoctorDutyKind.VERDICT_OVERRIDE
        else "surrogate_verdict"
    )
    actor = await resolve_voiced_actor(
        registry,
        reg_repo,
        kind=kind,
        duty=duty,  # type: ignore[arg-type]
        tg_group_id=row.tg_group_id,
        group_db_id=row.group_db_id,
        telegram_id=author_id,
    )
    if actor is None:
        return _refuse(
            "cited author has no rights",
            "refused: the cited message's author holds no right for THIS "
            "decision kind in this group — cite the message of someone the "
            "rights matrix allows",
            ctx,
        )
    return author_id, actor


async def _commit_repeat_entry(
    args: dict[str, Any], ctx: ToolContext, actor: Any
) -> int | ToolResult:
    answer = str(args.get("answer", ""))
    if answer not in _ANSWERS:
        return _refuse(
            "bad answer", f"error: answer must be one of {', '.join(_ANSWERS)}", ctx
        )
    when_date = args.get("when_date")
    if answer == "when":
        try:
            date.fromisoformat(str(when_date))
        except (TypeError, ValueError):
            return _refuse(
                "bad when_date",
                "refused: answer='when' needs when_date as an ISO date "
                "YYYY-MM-DD — ask when exactly she may return",
                ctx,
            )
    assert ctx.case_id is not None
    case_repo = await ctx.container.get(DoctorCaseRepository)
    snapshot = await case_repo.read_snapshot(ctx.case_id)
    sink = await ctx.container.get(CandidateDoctorSink)
    event_id, question_event_id = await sink.repeat_entry_decision(
        contact_id=ctx.contact_id or 0,
        case_id=ctx.case_id,
        round_no=snapshot.rounds[-1].no if snapshot.rounds else 0,
        answer=answer,
        when_date=str(when_date) if when_date is not None else None,
        note=str(args["note"]) if args.get("note") else None,
        clinician_id=actor.clinician_id,
        clinician_kind=actor.clinician_kind,
        created_by=ctx.telegram_id,
        dialog_id=ctx.signals.dialog_id,
        full_ru=str(args.get("full_ru") or ""),
        full_uz=str(args.get("full_uz") or ""),
        group_key=ctx.proposal_id,
    )
    # f9 §4.6 repeat-entry parity: the sink resolved which open question the
    # ruling answered — the handler's repaint + sweep-release cascade reads it.
    ctx.signals.question_event_id = question_event_id
    return int(event_id)


async def _commit_pre_entry(
    args: dict[str, Any], ctx: ToolContext, actor: Any
) -> int | ToolResult:
    """f9 §4.6: record the doctor's ruling on a pre-entry question.

    An ALLOW is provisional and never demands a motivation (C3a); a DENY closes
    the asked program for her, so it must carry the reason."""
    program = str(args.get("program", ""))
    if program not in _PROGRAMS:
        return _refuse(
            "bad program",
            f"error: program must be one of {', '.join(_PROGRAMS)}",
            ctx,
        )
    answer = str(args.get("answer", ""))
    if answer not in _PRE_ENTRY_ANSWERS:
        return _refuse("bad answer", "error: pre_entry answer must be yes or no", ctx)
    when_date = args.get("when_date")
    if when_date is not None:
        try:
            date.fromisoformat(str(when_date))
        except (TypeError, ValueError):
            return _refuse(
                "bad when_date",
                "refused: when_date must be an ISO date YYYY-MM-DD",
                ctx,
            )
    motivation = str(args.get("motivation") or "").strip()
    if answer == "no" and not motivation:
        return _refuse(
            "empty motivation",
            "refused: a pre-entry deny needs the doctor's reason — ask why, once",
            ctx,
        )
    assert ctx.case_id is not None
    sink = await ctx.container.get(CandidateDoctorSink)
    event_id, question_event_id = await sink.pre_entry_decision(
        PreEntryRuling(
            contact_id=ctx.contact_id or 0,
            case_id=ctx.case_id,
            # Both narrowed by the guards above (`_PROGRAMS` / `_PRE_ENTRY_ANSWERS`).
            program=cast(LabLinkProgram, program),
            answer=cast(PreEntryAnswer, answer),
            when_date=str(when_date) if when_date is not None else None,
            condition=str(args["condition"]) if args.get("condition") else None,
            motivation=motivation or None,
            note=str(args["note"]) if args.get("note") else None,
            full_ru=str(args.get("full_ru") or ""),
            full_uz=str(args.get("full_uz") or ""),
            clinician_id=actor.clinician_id,
            clinician_kind=actor.clinician_kind,
            group_key=ctx.proposal_id,
            created_by=ctx.telegram_id,
            dialog_id=ctx.signals.dialog_id,
        )
    )
    ctx.signals.question_event_id = question_event_id
    return int(event_id)


async def _commit_program_switch(
    args: dict[str, Any], ctx: ToolContext
) -> int | ToolResult:
    program = str(args.get("program", ""))
    if program not in _PROGRAMS:
        return _refuse(
            "bad program",
            f"error: program must be one of {', '.join(_PROGRAMS)}",
            ctx,
        )
    motivation = str(args.get("motivation", "")).strip()
    if not motivation:
        return _refuse(
            "empty motivation",
            "refused: a program switch needs the decision's motivation "
            "(policy B) — ask why, once",
            ctx,
        )
    contacts = await ctx.container.get(ContactByIdReader)
    try:
        contact = await contacts.get_by_id(ctx.contact_id or 0)
    except ContactNotFoundError:
        # contact_id is CODE-supplied (the topic's own case link) — a missing
        # row is a wiring/deletion anomaly, not a business state; the event's
        # prev_program=None must stay distinguishable in the logs (§5).
        logger.warning(
            "observer_decision_contact_missing",
            contact_id=ctx.contact_id,
            tool="record_decision",
        )
        contact = None
    sink = await ctx.container.get(CandidateDoctorSink)
    event_id: int = await sink.program_switched_by_doctor(
        contact_id=ctx.contact_id or 0,
        program=program,
        prev_program=(
            str(contact.program_type)
            if contact is not None and contact.program_type
            else None
        ),
        motivation=motivation,
        created_by=ctx.telegram_id,
        dialog_id=ctx.signals.dialog_id,
    )
    return event_id


async def _run_record_decision(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    if (refusal := _check_seam(ctx)) is not None:
        return refusal
    assert ctx.case_id is not None
    kind_raw = str(args.get("kind", ""))
    if kind_raw not in _RECORDABLE_KINDS:
        return _refuse(
            "bad kind",
            f"error: kind must be one of {', '.join(_RECORDABLE_KINDS)}",
            ctx,
        )
    kind = DecisionKind(kind_raw)

    resolved = await _cited_actor(ctx, kind, args)
    if not isinstance(resolved, tuple):
        return resolved
    _author_id, actor = resolved

    if kind is DecisionKind.REPEAT_ENTRY:
        committed = await _commit_repeat_entry(args, ctx, actor)
    elif kind is DecisionKind.PRE_ENTRY:
        committed = await _commit_pre_entry(args, ctx, actor)
    else:
        committed = await _commit_program_switch(args, ctx)
    if not isinstance(committed, int):
        return committed

    # The event is the commit point — set the code-side truth strictly AFTER
    # the insert returned (the verdict_committed pattern; Clarify 4).
    ctx.signals.decision_committed = True
    ctx.signals.decision_event_id = committed
    # f9 §4.6: the commit cascade repaints from THESE, never from the words.
    ctx.signals.decision_kind = kind.value
    if kind in (DecisionKind.PRE_ENTRY, DecisionKind.REPEAT_ENTRY):
        ctx.signals.decision_answer = str(args.get("answer") or "")
    # The no-button flow (2026-08-17): the question-ruling cascade rides the
    # tool call itself — a ruling that answers a pre-entry / linked question
    # repaints ❓→🟢/🔴 and releases the sweep hold (f9 §4.6 steps 3-4; this
    # used to run in the ✅-press handler).
    answers_question = kind is DecisionKind.PRE_ENTRY or (
        kind is DecisionKind.REPEAT_ENTRY and ctx.signals.question_event_id is not None
    )
    if answers_question:
        from apps.doctor.services.board_service import DoctorBoardService

        board = await ctx.container.get(DoctorBoardService)
        await board.commit_question_ruling_surface(
            case_id=ctx.case_id, allow=ctx.signals.decision_answer != "no"
        )
    logger.info(
        "doctor_tool_record_decision_committed",
        case_id=ctx.case_id,
        contact_id=ctx.contact_id,
        kind=kind.value,
        clinician_kind=actor.clinician_kind,
        event_id=committed,
    )
    return _text(f"recorded: {kind.value}")


def register() -> None:
    """Register `record_decision` on import (idempotent — global registry)."""
    if not any(t.name == "record_decision" for t in all_tools()):
        register_tool(
            AssistantTool(
                name="record_decision",
                description=(
                    "Record a NON-verdict decision the moment a rights holder "
                    "pronounces it: a repeat-entry ruling (yes / no / when+date; "
                    "a nurse's word counts here), a pre-entry ruling, or a "
                    "program switch (motivation required). Cite the rights "
                    "holder's #id; a later pronouncement replaces the recorded "
                    "one."
                ),
                input_schema=_DECISION_SCHEMA,
                roles=frozenset(),
                run=_run_record_decision,
                surfaces=frozenset({Surface.DOCTOR_OPERATOR}),
            )
        )


register()
