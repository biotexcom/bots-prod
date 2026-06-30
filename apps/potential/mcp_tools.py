"""Registers the `report_potential` assistant tool. Imported at provider
discovery (apps/potential/providers/pipeline_report.py) so registration runs once at
startup — adding a tool = adding a file, zero edits in libs/main."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from typing import Any

import structlog
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BufferedInputFile

from apps.potential.errors import ReportBuildError
from apps.potential.services.pipeline_report_service import PipelineReportService
from apps.potential.services.report.templates.caption import ReportCaptionTemplates
from libs.llm.mcp.registry import (
    AssistantTool,
    ToolContext,
    ToolResult,
    all_tools,
    register_tool,
)
from libs.models.enums import ManagerRole
from libs.reporting.report_window import validate_window
from libs.templates.report import ReportTemplates

logger = structlog.get_logger(__name__)

_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "start": {"type": "string", "description": "ISO date YYYY-MM-DD"},
        "end": {"type": "string", "description": "ISO date YYYY-MM-DD"},
        "mode": {"type": "string", "enum": ["file", "data"], "default": "data"},
        "period_label": {
            "type": "string",
            "description": (
                "the period in the manager's language for the file caption, "
                "e.g. «за июнь»"
            ),
        },
        "manager": {
            "type": "string",
            "description": "mode=data scope: keep only this manager's pseudonym",
        },
        "name": {
            "type": "string",
            "description": "mode=data scope: keep only girls whose name contains this",
        },
        "only_overdue": {
            "type": "boolean",
            "description": "mode=data scope: keep only girls with an overdue stage",
        },
        "only_donors": {
            "type": "boolean",
            "description": "mode=data scope: keep only donor/surrogate+donor programs",
        },
    },
    "required": ["start", "end"],
}


def _text(text: str, *, is_error: bool = False) -> ToolResult:
    out: ToolResult = {"content": [{"type": "text", "text": text}]}
    if is_error:
        out["is_error"] = True
    return out


async def _run(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    try:
        start = date.fromisoformat(args["start"])
        end = date.fromisoformat(args["end"])
        validate_window(start, end)
    except (ValueError, KeyError, TypeError) as e:
        logger.info("report_tool_clarify", error=str(e))
        return _text(f"clarify: {e}")
    svc = await ctx.container.get(PipelineReportService)
    try:
        if args.get("mode") == "file":
            report = await svc.build_file(start, end, kind="custom")
            if report is None:
                return _text("no girls in window")
            period_phrase = args.get("period_label") or f"{start:%d.%m}–{end:%d.%m}"
            sent = await ctx.bot.send_document(
                ctx.telegram_id,
                BufferedInputFile(report.data, filename=report.filename),
                caption=ReportCaptionTemplates.report_ready_caption(period_phrase),
            )
            # §11.2: the file+caption IS the complete answer — record its id so the
            # handler suppresses a duplicate text bubble. (The empty-window branch
            # leaves the signal unset so Claude still narrates "no girls"; the
            # failure branch sets it after delivering a fixed apology.)
            ctx.signals.delivered_message_id = sent.message_id
            logger.info(
                "report_tool_file_sent",
                tid=ctx.telegram_id,
                start=str(start),
                end=str(end),
                msg_id=sent.message_id,
            )
            return _text("file sent — caption delivered; do not send another message")
        data = await svc.compact_data(
            start,
            end,
            manager=args.get("manager"),
            name=args.get("name"),
            only_overdue=bool(args.get("only_overdue")),
            only_donors=bool(args.get("only_donors")),
        )
        return _text(json.dumps(data, ensure_ascii=False))
    except (ReportBuildError, TelegramAPIError, OSError):
        # No silent failure (error-handling.md §3, logging.md §5): log so
        # TelegramErrorHandler forwards it to the topic. Deliver a FIXED bilingual
        # apology OURSELVES (not via Claude's paraphrase/translation) and record it
        # so the handler suppresses a duplicate (§11.2). If even that send fails,
        # fall back to a Claude-relayed text (still is_error → topic-logged).
        logger.exception(
            "report_tool_failed", tid=ctx.telegram_id, start=str(start), end=str(end)
        )
        try:
            sent = await ctx.bot.send_message(
                ctx.telegram_id, ReportTemplates.build_failed()
            )
        except TelegramAPIError:
            return _text(
                "report build failed — tell the user to try again later",
                is_error=True,
            )
        ctx.signals.delivered_message_id = sent.message_id
        return _text(
            "apology delivered to the user — do not send another message",
            is_error=True,
        )


_COUNTS_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "start": {"type": "string", "description": "ISO date YYYY-MM-DD"},
        "end": {"type": "string", "description": "ISO date YYYY-MM-DD"},
    },
    "required": ["start", "end"],
}


async def _run_counts(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    try:
        start = date.fromisoformat(args["start"])
        end = date.fromisoformat(args["end"])
        validate_window(start, end)
    except (ValueError, KeyError, TypeError) as e:
        logger.info("counts_tool_clarify", error=str(e))
        return _text(f"clarify: {e}")
    svc = await ctx.container.get(PipelineReportService)
    try:
        counts = await svc.compact_counts(start, end)
    except (ReportBuildError, OSError):
        # Mirror report_potential: no silent failure — log so the error topic
        # gets it, return is_error so Claude apologizes instead of hallucinating.
        logger.exception(
            "counts_tool_failed", tid=ctx.telegram_id, start=str(start), end=str(end)
        )
        return _text(
            "counts build failed — tell the user to try again later", is_error=True
        )
    payload = {name: asdict(mc) for name, mc in counts.items()}
    logger.info(
        "counts_tool_pulled",
        tid=ctx.telegram_id,
        start=str(start),
        end=str(end),
        managers=len(payload),
    )
    return _text(json.dumps(payload, ensure_ascii=False))


def register() -> None:
    # Guard EACH tool independently (idempotent): provider discovery may import
    # this more than once. A single early-return would skip later registrations.
    if not any(t.name == "report_potential" for t in all_tools()):
        register_tool(
            AssistantTool(
                name="report_potential",
                description=(
                    "Build or query the Потенциальные pipeline analytics report for a "
                    "date window. mode=file sends an .xlsx to the user; mode=data "
                    "returns a compact summary to answer questions. start/end are ISO "
                    "dates."
                ),
                input_schema=_INPUT_SCHEMA,
                roles=frozenset(ManagerRole),  # report identical for ALL roles
                run=_run,
            )
        )
    if not any(t.name == "potential_counts" for t in all_tools()):
        register_tool(
            AssistantTool(
                name="potential_counts",
                description=(
                    "Потенциальные pipeline — ready per-manager stage COUNTS for a "
                    "date window. USE THIS to answer 'how many', 'how many at stage "
                    "X', 'compare managers', 'across how many managers' WITHOUT the "
                    "file: you READ the numbers, never recount chains. Per manager: "
                    "`now` (each active girl in EXACTLY ONE current bucket — 🆕 / 🌙 / "
                    "💊 / 🧪 / 🤒 / 🥼 / 🥼🥼 / 💉 / ✈️ / 🔖 / 💤 idle; exited girls "
                    "excluded) and `period` (the funnel row for the window: Зашло, "
                    "stages, 🛫, Конв.). Lists EVERY active manager (zero-filled) so "
                    "you can resolve a typed name and answer '0'. start/end ISO dates."
                ),
                input_schema=_COUNTS_INPUT_SCHEMA,
                roles=frozenset(ManagerRole),
                run=_run_counts,
            )
        )


register()
