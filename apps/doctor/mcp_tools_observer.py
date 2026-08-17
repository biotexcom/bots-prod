"""The observer's deep-read hand (f7 §4.4) — own file, the
`mcp_tools_decision.py` size-gate precedent; self-registers on import.

`propose_relay` is DELETED (2026-08-17, the no-button rework): the doctor⇄
manager correspondence no longer flows through the bot — the manager writes in
the doctor group herself, and the brain's one function is recording decisions.

`read_case_file` is the deep read for the unforeseen (STATE deviations stay
the 95% path): a stored case file by NUMBER through the existing vision route.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import structlog

from apps.doctor.mcp_tools import _error, _file_ids_by_no, _text
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from libs.files.repo import FilesRepository
from libs.llm.engine.document_reader import DocumentReaderService
from libs.llm.mcp.registry import (
    AssistantTool,
    ToolContext,
    ToolResult,
    all_tools,
    register_tool,
)
from libs.models.enums import Surface

if TYPE_CHECKING:
    from apps.doctor.models.case import DoctorCase
    from apps.doctor.models.snapshot import DoctorCaseSnapshot

logger = structlog.get_logger(__name__)

_READ_CASE_FILE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "file_no": {
            "type": "integer",
            "description": "the case file NUMBER to read (never a file id)",
        },
        "captured_file_id": {
            "type": "integer",
            "description": (
                "the id from a `[file f<id>]` marker line — deep-read a bare "
                "file a clinic member just dropped (use EXACTLY ONE of file_no "
                "/ captured_file_id)"
            ),
        },
        "prompt": {"type": "string", "description": "what to look for in it"},
    },
    "required": ["prompt"],
}


def _refuse(tool: str, reason: str, text: str, ctx: ToolContext) -> ToolResult:
    logger.info(
        "observer_tool_refused",
        tool=tool,
        reason=reason,
        case_id=ctx.case_id,
        manager_id=ctx.telegram_id,
    )
    return _error(text)


async def _case_and_snapshot(
    ctx: ToolContext, tool: str
) -> tuple[DoctorCase, DoctorCaseSnapshot] | ToolResult:
    if ctx.case_id is None:
        logger.error("observer_tool_no_case", tool=tool, manager_id=ctx.telegram_id)
        return _error(
            "error: no doctor case in the dialog context — this tool works "
            "only inside a girl's topic (developers notified)"
        )
    case_repo = await ctx.container.get(DoctorCaseRepository)
    case = await case_repo.get(ctx.case_id)
    if case is None:
        logger.error("observer_tool_case_gone", tool=tool, case_id=ctx.case_id)
        return _error("error: the doctor case no longer exists (developers notified)")
    snapshot = await case_repo.read_snapshot(ctx.case_id)
    return case, snapshot


def _unknown_no_text(no: int, by_no: dict[int, str]) -> str:
    valid = ", ".join(str(n) for n in sorted(by_no)) or "none delivered yet"
    return (
        f"refused: unknown file number {no} — the files the doctor sees are "
        f"numbered: {valid}"
    )


def _int_arg(args: dict[str, Any], key: str) -> int | None:
    """A positive int arg, or None (JSON `true` is an int subclass — reject)."""
    raw = args.get(key)
    return raw if isinstance(raw, int) and raw is not True else None


async def _resolve_read_target(
    args: dict[str, Any],
    ctx: ToolContext,
    case: DoctorCase,
    snapshot: DoctorCaseSnapshot,
) -> str | ToolResult:
    """EXACTLY ONE of file_no / captured_file_id resolves to a telegram file id
    (f8b §4.9 / C14). A captured file must belong to THIS case's contact."""
    no = _int_arg(args, "file_no")
    captured = _int_arg(args, "captured_file_id")
    if (no is None) == (captured is None):
        return _refuse(
            "read_case_file",
            "needs exactly one of file_no / captured_file_id",
            "refused: pass EITHER a case file_no OR a captured_file_id (from a "
            "[file f<id>] marker) — never both, never neither",
            ctx,
        )
    if no is not None:
        by_no = _file_ids_by_no(snapshot)
        if no not in by_no:
            return _refuse(
                "read_case_file", "unknown file_no", _unknown_no_text(no, by_no), ctx
            )
        return by_no[no]
    files = await ctx.container.get(FilesRepository)
    record = await files.by_id(captured)  # type: ignore[arg-type]
    if record is None or record.telegram_file_id is None:
        return _refuse(
            "read_case_file",
            "captured file gone",
            "refused: that captured file is not on record",
            ctx,
        )
    if record.contact_id != case.contact_id:
        return _refuse(
            "read_case_file",
            "captured file belongs to another girl",
            "refused: that captured file belongs to a different girl",
            ctx,
        )
    return record.telegram_file_id


async def _run_read_case_file(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    resolved = await _case_and_snapshot(ctx, "read_case_file")
    if not isinstance(resolved, tuple):
        return resolved
    case, snapshot = resolved
    target = await _resolve_read_target(args, ctx, case, snapshot)
    if not isinstance(target, str):
        return target
    if ctx.on_stage is not None:
        ctx.on_stage("reading")
    service = await ctx.container.get(DocumentReaderService)
    facts = await service.read(
        telegram_id=ctx.telegram_id,
        prompt=str(args.get("prompt", "")),
        file_id=target,
        surface=ctx.surface or Surface.DOCTOR_OPERATOR,
    )
    payload: dict[str, Any] = {
        "doc_type": facts.doc_type,
        "fields": facts.fields,
        "structured": facts.structured,
        "parse_ok": facts.parse_ok,
    }
    return _text(json.dumps(payload, ensure_ascii=False))


def register() -> None:
    """Register the deep-read tool on import (idempotent — global registry)."""
    if not any(t.name == "read_case_file" for t in all_tools()):
        register_tool(
            AssistantTool(
                name="read_case_file",
                description=(
                    "Deep-read a STORED case file by its NUMBER (the ordinal "
                    "the doctor sees under it) — for the unforeseen; the STATE "
                    "deviations already cover the common reads."
                ),
                input_schema=_READ_CASE_FILE_SCHEMA,
                roles=frozenset(),
                run=_run_read_case_file,
                surfaces=frozenset({Surface.DOCTOR_OPERATOR}),
            )
        )


register()
