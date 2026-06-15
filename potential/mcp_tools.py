"""Registers the `report_potential` assistant tool. Imported at provider
discovery (potential/providers/pipeline_report.py) so registration runs once at
startup — adding a tool = adding a file, zero edits in libs/main."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import structlog
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BufferedInputFile

from libs.common.report_window import validate_window
from libs.mcp.registry import (
    AssistantTool,
    ToolContext,
    ToolResult,
    all_tools,
    register_tool,
)
from libs.models.enums import ManagerRole
from potential.errors import ReportBuildError
from potential.services.pipeline_report_service import PipelineReportService

logger = structlog.get_logger(__name__)

_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "start": {"type": "string", "description": "ISO date YYYY-MM-DD"},
        "end": {"type": "string", "description": "ISO date YYYY-MM-DD"},
        "mode": {"type": "string", "enum": ["file", "data"], "default": "data"},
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
            await ctx.bot.send_document(
                ctx.telegram_id,
                BufferedInputFile(report.data, filename=report.filename),
            )
            logger.info(
                "report_tool_file_sent",
                tid=ctx.telegram_id,
                start=str(start),
                end=str(end),
            )
            return _text("file sent")
        data = await svc.compact_data(start, end)
        return _text(json.dumps(data, ensure_ascii=False))
    except (ReportBuildError, TelegramAPIError, OSError):
        # No silent failure (error-handling.md §3, logging.md §5): the SDK/MCP
        # layer would otherwise swallow this into a generic tool error never seen
        # in the topic. Log so TelegramErrorHandler forwards it, and tell Claude
        # to apologize rather than hallucinate a result.
        logger.exception(
            "report_tool_failed", tid=ctx.telegram_id, start=str(start), end=str(end)
        )
        return _text(
            "report build failed — tell the user to try again later", is_error=True
        )


def register() -> None:
    if any(t.name == "report_potential" for t in all_tools()):
        return  # idempotent: provider discovery may import this more than once
    register_tool(
        AssistantTool(
            name="report_potential",
            description=(
                "Build or query the Потенциальные pipeline analytics report for a date "
                "window. mode=file sends an .xlsx to the user; mode=data returns a "
                "compact summary to answer questions. start/end are ISO dates."
            ),
            input_schema=_INPUT_SCHEMA,
            roles=frozenset(ManagerRole),  # report identical for ALL roles
            run=_run,
        )
    )


register()
