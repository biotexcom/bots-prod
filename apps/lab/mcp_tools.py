"""The lab-operator's hand — `place_file`.

The manager's word is a COMMAND (owner 2026-08-09): when the brain asked «what
is this file?» and the room answered WHICH panel item it is, the brain files
it through `place_file` — code does the placing and verifies the fact, the
model only decides. It refuses loudly when the seam lost the send
(`ctx.lab_send_id is None`) — a hand must never guess whose topic it is in.

`place_file` routes through `LabIntakeService.record()`, so every code gate
(the foreign-bytes fraud belt above all) still stands between the word and the
slot — a refused placement comes back as a refusal string the brain relays in
its own words.

Nothing is ever DELETED (owner 2026-08-09): a wrong or accidental file is
simply not filed — the brain says so in human words and the room's history
stays untouched.

Self-registering on import (the doctor `mcp_tools` pattern); surface-gated to
LAB_OPERATOR only.
"""

from __future__ import annotations

from typing import Any

import structlog

from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.slot_matcher import slots_for_words
from apps.lab.services.slotting import SlotDecision, SlottingInput
from libs.files.repo import FilesRepository
from libs.llm.mcp.registry import (
    AssistantTool,
    ToolContext,
    ToolResult,
    all_tools,
    register_tool,
)
from libs.models.enums import Surface

logger = structlog.get_logger(__name__)

_PLACE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "file": {
            "type": "integer",
            "description": "the file's number from its [file f<id>] marker",
        },
        "slot": {
            "type": "string",
            "description": (
                "the panel item the manager named, in his own words — e.g. "
                "'anketa', 'kichik tos UZI', 'biokimyo'. Code resolves the "
                "words to the slot; you never invent a slot id."
            ),
        },
    },
    "required": ["file", "slot"],
}


def _text(text: str) -> ToolResult:
    return {"content": [{"type": "text", "text": text}]}


def _error(text: str) -> ToolResult:
    return {"content": [{"type": "text", "text": text}], "is_error": True}


async def _run_place_file(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    if ctx.lab_send_id is None:
        logger.error("lab_tool_place_file_no_send", tid=ctx.telegram_id)
        return _error("error: this dialog carries no send — nothing to place into")
    file_no = args.get("file")
    slot_words = str(args.get("slot") or "").strip()
    if not isinstance(file_no, int) or isinstance(file_no, bool) or not slot_words:
        return _error("refused: pass the file number and the slot words")
    # Imported lazily: the service module imports the dialog provider, which
    # imports THIS module for tool registration — a top-level import would be
    # the circular half of that triangle.
    from apps.lab.services.lab_intake_service import LabIntakeService

    async with ctx.container() as req:
        files = await req.get(FilesRepository)
        repo = await req.get(LabRepository)
        svc = await req.get(LabIntakeService)
        record = await files.by_id(file_no)
        if record is None or not record.telegram_file_id:
            return _error(f"refused: file f{file_no} is unknown")
        snapshot = await repo.read_snapshot(ctx.lab_send_id)
        hits = slots_for_words(slot_words, snapshot)
        if not hits:
            items = ", ".join(s.panel_item for s in snapshot.slots)
            return _error(
                f"refused: '{slot_words}' matches no panel item; her panel: {items}"
            )
        if len(hits) > 1:
            return _error(
                f"refused: '{slot_words}' is ambiguous ({', '.join(sorted(hits))})"
                " — ask which one is meant"
            )
        out = await svc.record(
            send_id=ctx.lab_send_id,
            inp=SlottingInput(
                file_id=record.telegram_file_id,
                name_match=True,
                is_form=True,
                in_panel=True,
                # The manager's word overrides the date guesswork — a placed
                # file is undated (undated = fresh by the rulebook).
                form_date=None,
                decisions=[SlotDecision(panel_item=hits[0], analysis_name=slot_words)],
                seen_description=f"placed by the manager's word: {slot_words}",
            ),
            operator_id=ctx.telegram_id,
        )
        verdict = str(out.get("verdict"))
    logger.info(
        "lab_tool_place_file",
        send_id=ctx.lab_send_id,
        file=file_no,
        slot=hits[0],
        verdict=verdict,
        tid=ctx.telegram_id,
    )
    if verdict in ("accepted", "accepted_stale"):
        # Fix (owner 2026-08-10): the hand skipped the repaint + completeness
        # halves of the normal intake path — the card lied 35/39 while the DB
        # said 36/39. Same service, same seams, best-effort.
        await svc.finish_manual_place(ctx.lab_send_id, operator_id=ctx.telegram_id)
        return _text(f"placed: {hits[0]}")
    return _text(
        f"not placed — the code gate refused it: {verdict}. Relay this in your"
        " own words."
    )


def register() -> None:
    """Register the lab hands on import (idempotent — the registry is global)."""
    names = {t.name for t in all_tools()}
    if "place_file" not in names:
        register_tool(
            AssistantTool(
                name="place_file",
                description=(
                    "Place a file into a panel slot BY THE MANAGER'S WORD. Call"
                    " ONLY after the room answered your question about the file"
                    " («bu anketa», «kichik tos UZI»). Pass the file's"
                    " marker number and the slot exactly as the manager worded"
                    " it — code resolves the words and every safety gate still"
                    " runs."
                ),
                input_schema=_PLACE_SCHEMA,
                roles=frozenset(),
                run=_run_place_file,
                surfaces=frozenset({Surface.LAB_OPERATOR}),
            )
        )


register()
