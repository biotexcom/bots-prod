"""The `read_file` MCP tool — the operators' hands for reading documents
(design §4 / reuse §1.4). Self-registers on import (like potential/mcp_tools.py).

Gated to the CALLER surfaces (the operators that read documents), NOT to
DOCUMENT_READER itself (that is the spawn TARGET — it does not call the tool).
In MED0 NO production code imports this module, so it is unregistered in prod
(the only importer is its test). LAB2 — the first caller surface — MUST both
import it (to trigger register_tool, cf. apps/potential/providers/pipeline_report.py's
`import apps.potential.mcp_tools  # noqa: F401`) AND ship the lab_operator surface;
the surface gate then keeps it scoped to lab_operator/doctor_operator/
manager_analyses. The service is tested directly (Task 7); the gate via the
synthetic surface set (Task 5).
"""

from __future__ import annotations

import dataclasses
import json
from typing import Any

import structlog

from libs.core.passport_dates import passport_date_checks
from libs.core.timezone import business_today
from libs.llm.engine.document_reader import DocumentReaderService
from libs.llm.mcp.registry import AssistantTool, ToolContext, ToolResult, register_tool
from libs.models.enums import Surface

logger = structlog.get_logger(__name__)

_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "prompt": {
            "type": "string",
            "description": "What to read + which document is attached this turn.",
        }
    },
    "required": ["prompt"],
}


async def _run(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    if ctx.on_stage is not None:
        ctx.on_stage("reading")  # 👀 ladder icon while vision reads (fix-2 §4.11A)
    # Resolve from the APP parent container — NEVER the closed REQUEST
    # sub-container (the MCP1 lesson; reuse §8).
    service = await ctx.container.get(DocumentReaderService)
    facts = await service.read(
        telegram_id=ctx.telegram_id,
        prompt=str(args.get("prompt", "")),
        file_id=ctx.file_id,
        surface=ctx.surface or Surface.DOCUMENT_READER,
    )
    payload: dict[str, Any] = {
        "doc_type": facts.doc_type,
        "fields": facts.fields,
        "structured": facts.structured,
        "parse_ok": facts.parse_ok,
    }
    if facts.doc_type == "passport":
        checks = passport_date_checks(facts.fields, today=business_today())
        if checks is not None:
            # fix-1 #2: relative-date facts computed by CODE — the brain
            # STATES them, never computes (models fail temporal arithmetic).
            payload["date_checks"] = dataclasses.asdict(checks)
    return {
        "content": [
            {"type": "text", "text": json.dumps(payload, ensure_ascii=False)}
        ]
    }


register_tool(
    AssistantTool(
        name="read_file",
        description=(
            "Read an attached document (passport / analysis form / receipt / "
            "conclusion) and return structured facts."
        ),
        input_schema=_INPUT_SCHEMA,
        roles=frozenset(),  # not role-gated — surface-gated only
        run=_run,
        surfaces=frozenset(
            {Surface.LAB_OPERATOR, Surface.DOCTOR_OPERATOR, Surface.MANAGER_ANALYSES}
        ),
    )
)
