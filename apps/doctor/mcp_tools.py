"""The doctor-operator's write tool — `record_response` (ф5 §4.6/§4.16-B).

The CODE floor under the verdict: the brain interrogates and proposes, but the
EVENT is written only when every invariant holds — motivation AND evidence,
a structural kind, the actor's rights, a closing step for cure-first, file
NUMBERS resolved through the case snapshot (the model never carries internal
ids), and the Latin guard on the one Uzbek field it produces.

Each refusal is a brain-facing directive that NAMES the missing thing, so the
ladder continues instead of looping (G5). Self-registering on import; surface-
gated to DOCTOR_OPERATOR only.
"""

from __future__ import annotations

from typing import Any

import structlog

from apps.doctor.config import DoctorRegistry
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import VERDICT_REASON_CODES
from apps.doctor.models.snapshot import DoctorCaseSnapshot
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from apps.doctor.services.board_service import DoctorBoardService, RecordedVerdict
from apps.doctor.services.verdict_rights import VerdictActor, resolve_verdict_actor
from libs.core.uzbek_latin import guard_uzbek_latin
from libs.doctor_link import (
    CandidateDoctorSink,
    DoctorVerdictKind,
    DoctorVerdictRecord,
    VerdictPlanStep,
)
from libs.llm.mcp.registry import (
    AssistantTool,
    MessageId,
    ToolContext,
    ToolResult,
    all_tools,
    register_tool,
)
from libs.models.enums import Surface

logger = structlog.get_logger(__name__)

_KINDS = tuple(k.value for k in DoctorVerdictKind)
_STEPS = ("treatment", "analyses")

_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {
            "type": "string",
            "enum": list(_KINDS),
            "description": (
                "the doctor's verdict: approved (fits, with or without a plan) / "
                "preliminary_approved (fits on what he has seen, but the panel "
                "is incomplete — needs at least one analyses step naming what "
                "she must still bring) / cure_first (treat, then decide) / "
                "rejected"
            ),
        },
        "motivation": {
            "type": "string",
            "description": (
                "the doctor's OWN reasoning, in his words — what the decision "
                "rests on (never your summary of medicine he did not say)"
            ),
        },
        "reason_code": {
            "type": "string",
            "description": "the closed reason code; use 'other' for anything else",
        },
        "composed_ru": {
            "type": "string",
            "description": (
                "REQUIRED for a bare approved verdict (kind=approved with an "
                "empty plan): your live 1–2 sentence human summary for the "
                "manager's card, Russian. Composed fresh — never a canned "
                "phrase."
            ),
        },
        "composed_uz": {
            "type": "string",
            "description": "the same live summary in Uzbek (Latin script)",
        },
        "evidence_file_nos": {
            "type": "array",
            "items": {"type": "integer"},
            "description": (
                "the file NUMBERS from your STATE list the decision rests on"
            ),
        },
        "plan": {
            "type": "array",
            "description": "the executable plan steps (empty for a bare verdict)",
            "items": {
                "type": "object",
                "properties": {
                    "order": {"type": "integer"},
                    "step": {"type": "string", "enum": list(_STEPS)},
                    "text_ru": {"type": "string"},
                    "text_uz": {"type": "string"},
                    "drug": {"type": "string"},
                    "dose": {"type": "string"},
                    "duration": {"type": "string"},
                    "closing": {
                        "type": "boolean",
                        "description": (
                            "true for the step that CONFIRMS recovery — a named "
                            "re-take or an external doctor's clearance"
                        ),
                    },
                },
                "required": ["order", "step", "text_ru", "text_uz", "closing"],
            },
        },
        "authorized_by_message_id": {
            "type": "integer",
            "description": (
                "the #id tag of the INPUT line where the rights holder pronounced "
                "the final decision — never invent it"
            ),
        },
        "verdict_pronounced": {
            "type": "boolean",
            "description": (
                "true ONLY when the rights holder himself expressed THIS kind "
                "in words (fits / does not fit / treat-and-decide-after). A "
                "kind YOU inferred — e.g. an admission derived from a bare "
                "prescription — is false, and the code will tell you to ask "
                "the fixed question instead"
            ),
        },
    },
    "required": [
        "kind",
        "motivation",
        "reason_code",
        "evidence_file_nos",
        "plan",
        "authorized_by_message_id",
        "verdict_pronounced",
    ],
}


def _text(text: str) -> ToolResult:
    return {"content": [{"type": "text", "text": text}]}


def _error(text: str) -> ToolResult:
    return {"content": [{"type": "text", "text": text}], "is_error": True}


def _refuse(reason: str, text: str, ctx: ToolContext) -> ToolResult:
    logger.info(
        "doctor_tool_record_response_refused",
        reason=reason,
        case_id=ctx.case_id,
        manager_id=ctx.telegram_id,
    )
    return _error(text)


def _file_ids_by_no(snapshot: DoctorCaseSnapshot) -> dict[int, str]:
    return {
        ref.file_no: ref.file_id for rnd in snapshot.rounds for ref in rnd.file_refs
    }


def _parse_plan(raw: Any) -> list[VerdictPlanStep] | None:
    """The plan steps, or None when a step names something outside `_STEPS`.

    REFUSED, not coerced. `step` decides WHICH manager flow executes the step
    (🤒 лечение vs 🧪 анализы), so silently rewriting an unknown value to
    "treatment" would file the doctor's prescription under the wrong workflow —
    quietly, and forever. Every other bad field in this tool is refused with a
    directive that names the problem; this one was the lone exception.
    """
    steps: list[VerdictPlanStep] = []
    for i, raw_step in enumerate(raw or [], start=1):
        if not isinstance(raw_step, dict):
            continue
        # The schema enum is ADVISORY (never enforced server-side) — re-validate.
        step_kind = str(raw_step.get("step", ""))
        if step_kind not in _STEPS:
            return None
        order_raw = raw_step.get("order", i)
        steps.append(
            VerdictPlanStep(
                order=int(order_raw) if str(order_raw).isdigit() else i,
                step=step_kind,  # type: ignore[arg-type]
                text_ru=str(raw_step.get("text_ru", "")),
                text_uz=str(raw_step.get("text_uz", "")),
                closing=bool(raw_step.get("closing")),
                drug=_opt(raw_step.get("drug")),
                dose=_opt(raw_step.get("dose")),
                duration=_opt(raw_step.get("duration")),
            )
        )
    return steps


def _opt(raw: object) -> str | None:
    return str(raw) if raw else None


def _latinize_plan(
    steps: list[VerdictPlanStep], *, case_id: int
) -> list[VerdictPlanStep]:
    """Invariant 7: `text_uz` is the ONE Uzbek output of an otherwise-RU brain
    (a manager reads it later) — it passes the Latin guard on its way to storage."""
    return [
        VerdictPlanStep(
            order=s.order,
            step=s.step,
            text_ru=s.text_ru,
            text_uz=guard_uzbek_latin(s.text_uz, field="plan_text_uz", case_id=case_id),
            closing=s.closing,
            drug=s.drug,
            dose=s.dose,
            duration=s.duration,
        )
        for s in steps
    ]


async def _rights(
    ctx: ToolContext,
    registry: DoctorRegistry,
    case: DoctorCase,
    *,
    telegram_id: int,
) -> VerdictActor | None:
    """The verdict right of `telegram_id` in the case's OWN group (ф5а §4.9):
    prefer the group the case was routed under (a doctor may serve two groups),
    fall back to his first-duty row for legacy NULL rows. The B1 caller passes
    the CITED author's id — never the presser's (that gate is the handler's)."""
    row = (
        registry.duty_for(case.doctor_id, case.group_db_id)
        if case.group_db_id is not None
        else None
    ) or registry.duty_row_for_doctor(case.doctor_id)
    if row is None:
        return None
    repo = await ctx.container.get(DoctorRegistryRepository)
    return await resolve_verdict_actor(
        registry,
        repo,
        # The case doctor's row IS the routed duty (never verdict_override —
        # chiefs are not case doctors), so it names the group for the matrix.
        duty=row.duty.value,  # type: ignore[arg-type]
        tg_group_id=row.tg_group_id,
        group_db_id=row.group_db_id,
        telegram_id=telegram_id,
    )


def _check_seam(ctx: ToolContext) -> ToolResult | None:
    """The ONE code precondition: a case in the context.

    The ✅-press gate is GONE (2026-08-17, the no-button rework): the brain
    records the moment a rights holder pronounces — the rights check on the
    cited author below is the whole authorization."""
    if ctx.case_id is None:
        logger.error("doctor_tool_record_response_no_case", manager_id=ctx.telegram_id)
        return _error(
            "error: no doctor case in the dialog context — this tool works only "
            "inside a girl's topic (developers notified)"
        )
    return None


def _check_substance(
    args: dict[str, Any], ctx: ToolContext, by_no: dict[int, str]
) -> ToolResult | None:
    """Invariants 1, 2 and 6's inputs — a structural kind, a real motivation, real
    evidence numbers — plus the reason-code check (unnumbered in the design's list).
    Invariant 7 (the Latin guard on `text_uz`) is NOT here: it lives in
    `_latinize_plan`. Each refusal NAMES what is missing."""
    if str(args.get("kind", "")) not in _KINDS:
        return _refuse(
            "bad kind", f"error: kind must be one of {', '.join(_KINDS)}", ctx
        )
    # The pronouncement attestation (owner 2026-08-18): every kind is the
    # rights holder's OWN expressed decision, never the brain's inference —
    # an admission derived from a bare prescription was the live case that
    # bought this cell. The fixed question is the road back.
    if not bool(args.get("verdict_pronounced")):
        return _refuse(
            "kind not pronounced",
            "refused: this kind was not pronounced by the rights holder — you "
            "inferred it. Ask the fixed question first: does she fit already "
            "now (treatment alongside), or treat first and decide after, or "
            "does she not fit?",
            ctx,
        )
    # Policy B (f7, owner Q3): motivation + evidence are mandatory ONLY on
    # `rejected`; other kinds record as voiced (provided values still validate).
    rejected = str(args.get("kind", "")) == DoctorVerdictKind.REJECTED.value
    if rejected and not str(args.get("motivation", "")).strip():
        return _refuse(
            "empty motivation",
            "refused: a rejected verdict needs the doctor's motivation — ask him "
            "what the decision rests on, in his own words",
            ctx,
        )
    evidence_nos = _evidence_nos(args)
    if rejected and not evidence_nos:
        return _refuse(
            "empty evidence",
            "refused: a rejected verdict needs evidence — point at the file "
            "NUMBERS from your STATE list the decision rests on and let him "
            "confirm them",
            ctx,
        )
    if str(args.get("reason_code", "")) not in VERDICT_REASON_CODES:
        return _refuse(
            "bad reason_code",
            "error: reason_code must be one of: "
            f"{', '.join(sorted(VERDICT_REASON_CODES))}",
            ctx,
        )
    unknown = [n for n in evidence_nos if n not in by_no]
    if unknown:
        # G4 / F-Z8a: the model carries NUMBERS; naming the range keeps the
        # ladder moving instead of inviting an invented id.
        valid = f"1..{max(by_no)}" if by_no else "none"
        return _refuse(
            "unknown file_no",
            f"error: file number(s) {unknown} do not exist — valid range: {valid}",
            ctx,
        )
    return None


def _evidence_nos(args: dict[str, Any]) -> list[int]:
    return [
        int(n)
        for n in args.get("evidence_file_nos", [])
        if isinstance(n, int) and not isinstance(n, bool)
    ]


def _plan_refusal(
    plan: list[VerdictPlanStep] | None, *, kind: DoctorVerdictKind, ctx: ToolContext
) -> ToolResult | None:
    """The two plan invariants, or None when the plan is acceptable.

    A bad `step` is REFUSED, never coerced (it picks the manager's flow), and
    cure-first without a closing step can never bring her back — the loop
    physically breaks.
    """
    if plan is None:
        return _refuse(
            "bad plan step",
            f"error: every plan step's `step` must be one of {', '.join(_STEPS)} — "
            "it decides which flow the manager runs for that step",
            ctx,
        )
    if kind is DoctorVerdictKind.REJECTED and plan:
        # Owner 2026-08-18 (the consistency matrix): a rejection never carries
        # a plan — «does not fit, but treat her» is a contradiction; the plan
        # belongs to an approved/cure_first kind, so one of the two halves is
        # mis-read. Re-read the words or ask.
        return _refuse(
            "rejected with a plan",
            "refused: a rejected verdict cannot carry plan steps — she is not "
            "in the program to run them. Either the kind or the plan is "
            "mis-read: re-read the words, or ask the fixed question.",
            ctx,
        )
    if kind is DoctorVerdictKind.CURE_FIRST and not any(s.closing for s in plan):
        return _refuse(
            "no closing step",
            "refused: cure-first needs a closing step — a named re-take or an "
            "external doctor's clearance. Ask what will confirm recovery.",
            ctx,
        )
    if kind is DoctorVerdictKind.PRELIMINARY_APPROVED and not any(
        s.step == "analyses" for s in plan
    ):
        return _refuse(
            "no analyses step",
            "refused: a preliminary verdict needs at least one analysis to "
            "finish it — what should she still bring?",
            ctx,
        )
    return None


def _composed_summary(
    args: dict[str, Any],
    *,
    kind: DoctorVerdictKind,
    plan: list[VerdictPlanStep],
    case_id: int,
) -> tuple[str | None, str | None] | None:
    """fix-1 F2-59: the doctor's live manager-card summary.

    REQUIRED for a BARE approved verdict (approved with an empty plan) — that
    card would otherwise carry nothing human — and ALWAYS for
    `preliminary_approved` (fix-4, clarify #4): F2-68 case-2's accordion opens
    with an explicit «▎Предварительно подходит.» paragraph that no plan step
    can be derived into. Returns the (ru, uz) pair, or None when the belt must
    refuse (the refusal IS the one free in-turn retry).
    """
    composed_ru = str(args.get("composed_ru") or "").strip()
    composed_uz = str(args.get("composed_uz") or "").strip()
    required = kind is DoctorVerdictKind.PRELIMINARY_APPROVED or (
        kind is DoctorVerdictKind.APPROVED and not plan
    )
    if required and not (composed_ru and composed_uz):
        return None
    if composed_uz:
        composed_uz = guard_uzbek_latin(
            composed_uz, field="composed_uz", case_id=case_id
        )
    return composed_ru or None, composed_uz or None


async def _run_record_response(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    if (refusal := _check_seam(ctx)) is not None:
        return refusal
    assert ctx.case_id is not None  # narrowed by _check_seam
    case_id = ctx.case_id

    case_repo = await ctx.container.get(DoctorCaseRepository)
    case = await case_repo.get(case_id)
    if case is None:
        logger.error("doctor_tool_record_response_case_gone", case_id=case_id)
        return _error("error: the doctor case no longer exists (developers notified)")
    snapshot = await case_repo.read_snapshot(case_id)
    if not snapshot.rounds or snapshot.header is None:
        return _refuse(
            "no round",
            "refused: no delivered round yet — nothing was sent to the doctor, "
            "so there is nothing to pronounce on",
            ctx,
        )

    by_no = _file_ids_by_no(snapshot)
    if (refusal := _check_substance(args, ctx, by_no)) is not None:
        return refusal

    # B1 (ф5а §4.18-B1): the verdict is authorized by the CITED line's author, not
    # by whoever pressed ✅ (the press is rights-gated in the handler — double lock,
    # D5). The model cites a #id; who that #id belongs to is CODE's word via
    # `ctx.speakers`, never the model's — so a hallucinated author cannot commit.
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
            "refused: cite the #id of the message that authorized the verdict — "
            "the [HH:MM #id] tag of the line where the rights holder pronounced "
            "the final decision",
            ctx,
        )
    registry = await ctx.container.get(DoctorRegistry)
    actor = await _rights(ctx, registry, case, telegram_id=author_id)
    if actor is None:
        return _refuse(
            "cited author has no rights",
            "refused: the cited message's author holds no verdict right in this "
            "group — only the duty doctor (or the главврач) may authorize; cite "
            "HIS message",
            ctx,
        )
    duty = registry.routing_duty_for_doctor(case.doctor_id)
    if duty is None:
        logger.error(
            "doctor_tool_record_response_no_duty",
            case_id=case_id,
            doctor_id=case.doctor_id,
        )
        return _error(
            "error: registry mis-seed — the case's doctor holds no verdict duty "
            "(developers notified)"
        )

    kind = DoctorVerdictKind(str(args["kind"]))
    plan = _parse_plan(args.get("plan"))
    if (refusal := _plan_refusal(plan, kind=kind, ctx=ctx)) is not None:
        return refusal
    assert plan is not None  # narrowed by _plan_refusal
    plan = _latinize_plan(plan, case_id=case_id)

    composed = _composed_summary(args, kind=kind, plan=plan, case_id=case_id)
    if composed is None:
        return _refuse(
            "missing composed summary",
            "refused: a bare approved verdict needs your live summary for the"
            " manager card — pass composed_ru and composed_uz (1–2 human"
            " sentences, composed fresh), then call record_response again",
            ctx,
        )
    composed_ru, composed_uz = composed

    evidence_nos = _evidence_nos(args)
    round_no = snapshot.rounds[-1].no
    sink = await ctx.container.get(CandidateDoctorSink)
    await sink.doctor_verdict(
        DoctorVerdictRecord(
            contact_id=case.contact_id,
            case_id=case.id,
            doctor_id=case.doctor_id,
            round_no=round_no,
            program=snapshot.header.program,
            duty=duty.value,  # type: ignore[arg-type]
            kind=kind,
            motivation=str(args["motivation"]).strip(),
            reason_code=str(args["reason_code"]),
            evidence_file_ids=[by_no[n] for n in evidence_nos],
            evidence_file_nos=evidence_nos,
            plan=plan,
            clinician_id=actor.clinician_id,
            clinician_kind=actor.clinician_kind,
            created_by=ctx.telegram_id,
            composed_ru=composed_ru,
            composed_uz=composed_uz,
        )
    )

    # The event is the commit point (G10) — set the code-side truth strictly
    # AFTER the insert returned, so a transport death cannot fake it (Clarify 4).
    ctx.signals.verdict_committed = True
    ctx.signals.verdict_kind = kind.value
    ctx.signals.verdict_has_treatment = any(s.step == "treatment" for s in plan)
    ctx.signals.verdict_has_analyses = any(s.step == "analyses" for s in plan)
    # The no-button flow (2026-08-17): the surface commit rides the tool call
    # itself — repaint + retitle + the VERDICT_COMMITTED case event, with no
    # formal record message (the brain's short human reply is the room's text).
    board = await ctx.container.get(DoctorBoardService)
    await board.commit_verdict_quiet(
        case_id=case.id,
        verdict=RecordedVerdict(
            text="",
            kind=kind,
            has_treatment=ctx.signals.verdict_has_treatment,
            has_analyses=ctx.signals.verdict_has_analyses,
        ),
        actor_id=ctx.telegram_id,
    )
    logger.info(
        "doctor_tool_record_response_committed",
        case_id=case.id,
        round_no=round_no,
        kind=kind.value,
        clinician_kind=actor.clinician_kind,
        steps=len(plan),
    )
    return _text(f"recorded: {kind.value}")


def register() -> None:
    """Register `record_response` on import (idempotent — the registry is global)."""
    if not any(t.name == "record_response" for t in all_tools()):
        register_tool(
            AssistantTool(
                name="record_response",
                description=(
                    "Record the doctor's verdict for this girl the moment a rights "
                    "holder (the duty doctor or the chief doctor) pronounces the "
                    "final decision in the room: the kind, his own motivation, the "
                    "reason code, the evidence file numbers and the executable "
                    "plan. A later pronouncement replaces the recorded one — call "
                    "again with the new decision. The code refuses a verdict "
                    "without rights, without motivation/evidence on rejected, or "
                    "without a closing step on cure_first."
                ),
                input_schema=_RESPONSE_SCHEMA,
                roles=frozenset(),
                run=_run_record_response,
                surfaces=frozenset({Surface.DOCTOR_OPERATOR}),
            )
        )


register()
