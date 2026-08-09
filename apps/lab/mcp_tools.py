"""The lab-operator's hands — `place_file` and `discard_file`.

The manager's word is a COMMAND (owner 2026-08-09): when the brain asked «what
is this file?» and the room answered, the brain executes the answer through
these two tools — code does the placing/deleting and verifies the fact, the
model only decides WHICH hand to use. Both refuse loudly when the seam lost
the send (`ctx.lab_send_id is None`) — a hand must never guess whose topic it
is in.

`place_file` routes through `LabIntakeService.record()`, so every code gate
(the foreign-bytes fraud belt above all) still stands between the word and the
slot — a refused placement comes back as a refusal string the brain relays in
its own words.

`discard_file` removes the named messages from BOTH rooms (the mirror twins
resolved through the rooms feed) and journals the fact; the archive copy of
the file stays — the total-capture contract is not a chat-cleanup casualty.

Self-registering on import (the doctor `mcp_tools` pattern); surface-gated to
LAB_OPERATOR only.
"""

from __future__ import annotations

from typing import Any

import structlog
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound

from apps.lab.config import LabConfig, lab_and_room_for_chat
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
from libs.rooms.feed import RoomFeed
from libs.rooms.models import RoomRef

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

_DISCARD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "file": {
            "type": "integer",
            "description": "the file's number from its [file f<id>] marker",
        },
        "message_ids": {
            "type": "array",
            "items": {"type": "integer"},
            "description": (
                "every message to remove from the topic: the file message's "
                "#id plus the related lines (your question, the manager's "
                "answer) — the whole accidental trace"
            ),
        },
    },
    "required": ["file", "message_ids"],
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
        return _text(f"placed: {hits[0]}")
    return _text(
        f"not placed — the code gate refused it: {verdict}. Relay this in your"
        " own words."
    )


async def _run_discard_file(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    if ctx.lab_send_id is None or ctx.chat_id is None:
        logger.error("lab_tool_discard_file_no_seam", tid=ctx.telegram_id)
        return _error("error: this dialog carries no send/topic — nothing to discard")
    file_no = args.get("file")
    raw_ids = args.get("message_ids")
    if not isinstance(file_no, int) or isinstance(file_no, bool):
        return _error("refused: pass the file number")
    if not isinstance(raw_ids, list) or not raw_ids:
        return _error("refused: pass the message ids to remove")
    message_ids = [m for m in raw_ids if isinstance(m, int) and not isinstance(m, bool)]
    if not message_ids:
        return _error("refused: pass the message ids to remove")
    async with ctx.container() as req:
        files = await req.get(FilesRepository)
        repo = await req.get(LabRepository)
        feed = await req.get(RoomFeed)
        registry = await req.get(dict[int, LabConfig])
        record = await files.by_id(file_no)
        if record is None:
            return _error(f"refused: file f{file_no} is unknown")
        other_room, other_ids = await _mirror_twins(
            feed, registry, chat_id=ctx.chat_id, message_ids=message_ids
        )
        deleted = await _delete_batch(ctx, ctx.chat_id, message_ids)
        if other_room is not None and other_ids:
            deleted += await _delete_batch(ctx, other_room.group_id, other_ids)
        await repo.journal_file_discarded(
            ctx.lab_send_id,
            record.telegram_file_id or f"f{file_no}",
            created_by=ctx.telegram_id,
        )
    logger.info(
        "lab_tool_discard_file",
        send_id=ctx.lab_send_id,
        file=file_no,
        requested=len(message_ids),
        deleted=deleted,
        tid=ctx.telegram_id,
    )
    return _text(f"discarded: {deleted} message(s) removed; the file is dropped")


async def _mirror_twins(
    feed: RoomFeed,
    registry: dict[int, LabConfig],
    *,
    chat_id: int,
    message_ids: list[int],
) -> tuple[RoomRef | None, list[int]]:
    """The OTHER room and the twin ids of these messages there. The feed keys
    by the rooms-table id, not the chat id (the mirror's own twin_of call
    sites are the precedent)."""
    pair = lab_and_room_for_chat(registry, chat_id)
    if pair is None:
        return None, []
    cfg, this_room = pair
    other_room = next(
        (room for room in cfg.rooms.values() if room.group_id != chat_id), None
    )
    if other_room is None:
        return None, []
    twins: list[int] = []
    for mid in message_ids:
        twin = await feed.twin_of(this_room.room_id, mid)
        if twin is not None and twin.room_id == other_room.room_id:
            twins.append(twin.message_id)
    return other_room, twins


async def _delete_batch(ctx: ToolContext, chat_id: int, ids: list[int]) -> int:
    """Best-effort per-chat delete — a message already gone must not fail the
    discard (the fact still lands in the journal)."""
    try:
        await ctx.bot.delete_messages(chat_id=chat_id, message_ids=ids)
        return len(ids)
    except (TelegramBadRequest, TelegramNotFound) as exc:
        logger.warning(
            "lab_tool_discard_delete_failed",
            chat_id=chat_id,
            ids=ids,
            error=exc.message,
        )
        return 0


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
    if "discard_file" not in names:
        register_tool(
            AssistantTool(
                name="discard_file",
                description=(
                    "Remove an accidentally-uploaded file's whole trace from"
                    " the rooms. Call ONLY after the room said the upload was"
                    " an accident. Pass the file's marker number and every"
                    " message #id to remove (the file message, your question,"
                    " the answer). Code deletes them in BOTH rooms and records"
                    " the fact; the archive copy stays."
                ),
                input_schema=_DISCARD_SCHEMA,
                roles=frozenset(),
                run=_run_discard_file,
                surfaces=frozenset({Surface.LAB_OPERATOR}),
            )
        )


register()
