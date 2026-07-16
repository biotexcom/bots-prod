"""`record_decision` — the observer's non-verdict decision hand (f7 §4.6).

Confirm-gated (the ✅ turn only), DOCTOR_OPERATOR. Two kinds: `repeat_entry`
(the she-may-try-again ruling: yes / no / when+ISO date) and `program_switch`
(motivation REQUIRED — policy B). Rights: the CITED author resolved through
`ctx.speakers` (B1 — code's word, never the model's) against the full decision
matrix — a nurse's repeat-entry ruling COUNTS in group 1; she may never switch
a program. The doctor-driven donor-try after a reject KEEPS its dedicated
`record_donor_answer` flow — this tool is for switches OUTSIDE it.
"""

from __future__ import annotations

from datetime import date
from typing import Any, get_args

import structlog

from apps.doctor.config import DoctorRegistry
from apps.doctor.mcp_tools import _check_seam, _error, _text
from apps.doctor.models.enums import DoctorDutyKind
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from apps.doctor.services.decision_rights import DecisionKind, resolve_decision_actor
from libs.core.errors import ContactNotFoundError
from libs.doctor_link import CandidateDoctorSink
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

_DECISION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {
            "type": "string",
            "enum": ["repeat_entry", "program_switch"],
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
            "description": "repeat_entry only: the ruling",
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
            "description": "program_switch only: the target program",
        },
        "motivation": {
            "type": "string",
            "description": "program_switch only: WHY — REQUIRED (policy B)",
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
    actor = await resolve_decision_actor(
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
    event_id: int = await sink.repeat_entry_decision(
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
    )
    return event_id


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
    if kind_raw not in ("repeat_entry", "program_switch"):
        return _refuse(
            "bad kind", "error: kind must be repeat_entry or program_switch", ctx
        )
    kind = DecisionKind(kind_raw)

    resolved = await _cited_actor(ctx, kind, args)
    if not isinstance(resolved, tuple):
        return resolved
    _author_id, actor = resolved

    committed = (
        await _commit_repeat_entry(args, ctx, actor)
        if kind is DecisionKind.REPEAT_ENTRY
        else await _commit_program_switch(args, ctx)
    )
    if not isinstance(committed, int):
        return committed

    # The event is the commit point — set the code-side truth strictly AFTER
    # the insert returned (the verdict_committed pattern; Clarify 4).
    ctx.signals.decision_committed = True
    ctx.signals.decision_event_id = committed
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
                    "Record a NON-verdict decision: a repeat-entry ruling "
                    "(yes / no / when+date) or a program switch (motivation "
                    "required). Call ONLY after the person pressed ✅ on your "
                    "confirm screen; cite the rights holder's #id."
                ),
                input_schema=_DECISION_SCHEMA,
                roles=frozenset(),
                run=_run_record_decision,
                surfaces=frozenset({Surface.DOCTOR_OPERATOR}),
            )
        )


register()
