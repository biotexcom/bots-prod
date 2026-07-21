"""`record_donor_answer` — the §4.1-6 donor-try tool (ф6 T7).

After doctor-1 REJECTS a сурмама, the brain may ask whether to try her as an egg
donor. This tool records the rights-holder's yes/no: «yes» crosses the seam via
`DonorTrySink` (switch program → donor, write PROGRAM_SWITCHED, fire the T8
donor-slice forward to doctor 2); «no» writes nothing (the reject stop stands).

Own file (keeps `mcp_tools.py` within size gates); self-registers on import,
surface-gated to the doctor operator. Shares the B1 citation + rights machinery
with `record_response` (imported, not copied).
"""

from __future__ import annotations

from typing import Any

import structlog

from apps.doctor.config import DoctorRegistry
from apps.doctor.mcp_tools import _error, _rights, _text
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from libs.doctor_link import DonorTrySink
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

_ANSWERS = ("yes", "no")

_DONOR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answer": {
            "type": "string",
            "enum": list(_ANSWERS),
            "description": (
                "the rights holder's decision on trying the rejected сурмама as an "
                "egg donor: 'yes' switches her to the donor branch, 'no' keeps the "
                "full stop"
            ),
        },
        "authorized_by_message_id": {
            "type": "integer",
            "description": (
                "the #id tag of the INPUT line where the rights holder pronounced "
                "the decision — never invent it"
            ),
        },
    },
    "required": ["answer", "authorized_by_message_id"],
}


def _refuse(reason: str, text: str, ctx: ToolContext) -> ToolResult:
    logger.info(
        "doctor_tool_donor_answer_refused",
        reason=reason,
        case_id=ctx.case_id,
        manager_id=ctx.telegram_id,
    )
    return _error(text)


def _check_seam(ctx: ToolContext) -> ToolResult | None:
    if not ctx.confirmed:
        return _refuse(
            "not confirmed",
            "error: not confirmed — call record_donor_answer only after the person "
            "pressed ✅ on your confirm screen",
            ctx,
        )
    if ctx.case_id is None:
        logger.error("doctor_tool_donor_answer_no_case", manager_id=ctx.telegram_id)
        return _error(
            "error: no doctor case in the dialog context — this tool works only "
            "inside a girl's topic (developers notified)"
        )
    return None


async def _run_donor_answer(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    if (refusal := _check_seam(ctx)) is not None:
        return refusal
    assert ctx.case_id is not None  # narrowed by _check_seam

    case_repo = await ctx.container.get(DoctorCaseRepository)
    case = await case_repo.get(ctx.case_id)
    if case is None:
        logger.error("doctor_tool_donor_answer_case_gone", case_id=ctx.case_id)
        return _error("error: the doctor case no longer exists (developers notified)")

    # B1 (ф5а §4.18): the CITED line's author authorizes — CODE's word via
    # ctx.speakers, never the model's; only the duty doctor / главврач may.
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
            "refused: cite the #id of the message where the rights holder decided "
            "— the [HH:MM #id] tag of that line",
            ctx,
        )
    registry = await ctx.container.get(DoctorRegistry)
    actor = await _rights(ctx, registry, case, telegram_id=author_id)
    if actor is None:
        return _refuse(
            "cited author has no rights",
            "refused: the cited message's author holds no verdict right in this "
            "group — only the duty doctor (or the главврач) may decide; cite HIS "
            "message",
            ctx,
        )

    sink = await ctx.container.get(DonorTrySink)
    pre = await sink.donor_try_preconditions(case.contact_id)
    if not pre.latest_d1_rejected:
        return _refuse(
            "not a reject",
            "refused: the donor-try applies only after doctor-1 REJECTED the "
            "surrogacy — her latest verdict is not a reject",
            ctx,
        )
    if pre.effective_program not in ("surrogate", "surrogate_donor"):
        return _refuse(
            "wrong program",
            "refused: the donor-try applies to a сурмама / сурмама+донор girl only",
            ctx,
        )
    if not pre.donor_age_gate_open:
        return _refuse(
            "age gate closed",
            "refused: the donor age gate is closed — she is past the donor age. "
            "Decide it yourself; do not ask.",
            ctx,
        )

    answer = str(args.get("answer", ""))
    if answer == "no":
        # The ruling IS the outcome: without a committed signal the ✅ press's
        # C7 seatbelt (`_make_outcome_ok`) reads «outcome missing» and false-
        # pages the error topic on EVERY donor press (acceptance F2-05).
        ctx.signals.decision_committed = True
        ctx.signals.decision_kind = "donor_answer"
        ctx.signals.decision_answer = "no"
        logger.info(
            "doctor_tool_donor_answer_committed", case_id=ctx.case_id, answer="no"
        )
        return _text("recorded: no — full stop stands")
    if answer == "yes":
        await sink.record_donor_try_yes(
            contact_id=case.contact_id,
            case_id=case.id,
            dialog_id=ctx.signals.dialog_id,
            created_by=ctx.telegram_id,
        )
        ctx.signals.decision_committed = True
        ctx.signals.decision_kind = "donor_answer"
        ctx.signals.decision_answer = "yes"
        logger.info(
            "doctor_tool_donor_answer_committed", case_id=ctx.case_id, answer="yes"
        )
        return _text("recorded: yes — forwarded to the 2nd doctor")
    return _refuse("bad answer", "error: answer must be 'yes' or 'no'", ctx)


def register() -> None:
    """Register `record_donor_answer` on import (idempotent — registry global)."""
    if not any(t.name == "record_donor_answer" for t in all_tools()):
        register_tool(
            AssistantTool(
                name="record_donor_answer",
                description=(
                    "Record the rights holder's yes/no on trying a REJECTED сурмама "
                    "as an egg donor (§4.1-6). Call ONLY after he pressed ✅. «yes» "
                    "switches her to the donor branch and forwards her donor slice to "
                    "the 2nd doctor; «no» keeps the full stop. The code refuses "
                    "without rights, a citation, a real reject, or an open age gate."
                ),
                input_schema=_DONOR_SCHEMA,
                roles=frozenset(),
                run=_run_donor_answer,
                surfaces=frozenset({Surface.DOCTOR_OPERATOR}),
            )
        )


register()
