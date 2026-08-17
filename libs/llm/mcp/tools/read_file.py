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
from typing import Any, TypedDict

import structlog

from libs.core.mrz import verify_td3
from libs.core.passport_dates import mrz_candidate_line, passport_date_checks
from libs.core.timezone import business_today
from libs.llm.engine.document_reader import DocumentReaderService
from libs.llm.mcp.registry import AssistantTool, ToolContext, ToolResult, register_tool
from libs.models.enums import Surface
from libs.vision.prefetch import VisionPrefetchService
from libs.vision.prompt import perception_prompt_for

logger = structlog.get_logger(__name__)

_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "prompt": {
            "type": "string",
            "description": "What to read + which document is attached this turn.",
        },
        "file": {
            "type": "integer",
            "description": (
                "A stored file's marker number (the NN of its [file fNN] "
                "line) — read THAT file instead of the one attached to this "
                "turn. This is what makes a re-look possible on a later, "
                "text-only turn (the re-look ladder): the file is already "
                "stored, nobody needs to re-send it."
            ),
        },
    },
    "required": ["prompt"],
}


_TD3_LINE_LEN = 44

# Named to the eye, not to us: «line 2 must be exactly 44 chars» is the one
# instruction that fixes a dropped character (C32).
_REREAD_SUFFIX = (
    "\nThe MRZ line failed its check digits on: {failing}. Re-read the MRZ strip "
    "character by character; line 2 must be exactly 44 characters."
)


class MrzChecksPayload(TypedDict, total=False):
    """The `mrz_checks` block of the tool payload (fix-3 Post-work: a typo in
    the writer or either reader is a mypy error now, not a silent None)."""

    present: bool
    shape_ok: bool
    doc_number_ok: bool
    dob_ok: bool
    expiry_ok: bool
    composite_ok: bool
    all_ok: bool


def _mrz_checks(fields: dict[str, str]) -> MrzChecksPayload:
    """The machine's own arithmetic over the strip the eye transcribed.

    A red block does NOT mean the document is false — it means the READING is
    (fix-3 §4.1, case-bank C32: a one-character misread had the brain calling a
    valid passport forged). No strip at all → `{"present": False}`; absence is
    a fact, not a failure."""
    line = mrz_candidate_line(fields)
    if line is None:
        return {"present": False}
    shape_ok = len(line) == _TD3_LINE_LEN
    verdict = verify_td3(line)  # a wrong-length line comes back all-False
    return {
        "present": True,
        "shape_ok": shape_ok,
        "doc_number_ok": verdict.doc_number_ok,
        "dob_ok": verdict.dob_ok,
        "expiry_ok": verdict.expiry_ok,
        "composite_ok": verdict.composite_ok,
        "all_ok": shape_ok and verdict.ok,
    }


def _failing_members(checks: MrzChecksPayload) -> str:
    return ", ".join(
        name
        for name in ("shape", "doc_number", "dob", "expiry", "composite")
        if checks.get(f"{name}_ok") is False
    )


def _perception_mime(file_kind: str | None) -> str:
    """The mime the perception selector needs. Only the video/non-video split
    changes the prompt. `ctx.file_kind` is the CODE-supplied TRANSPORT kind, so
    a video sent as a Telegram document reads with the image prompt on this
    LIVE path (the prefetch, which sees the real mime, uses the video prompt) —
    a degraded-but-readable edge, not a crash."""
    return "video/mp4" if file_kind == "video" else "image/jpeg"


# T41: the second look is ONE fresh call per file. Said to the MODEL, not
# logged and swallowed — it has to know the answer it already has is the answer.
_ALREADY_READ = (
    "This file was already read this turn. The reading you have is the reading "
    "there is — a second look at the same bytes returns the same answer. Ask the "
    "room instead."
)


async def _marker_file_id(ctx: ToolContext, file_no: int) -> str | None:
    """Resolve a `[file fNN]` marker number to its stored telegram file id.

    Live gap 2026-08-11 (`read_file_no_file_id`): the re-look ladder told the
    brain to re-read with the operator's hint, but a hint arrives on a
    TEXT-only turn — `ctx.file_id` is None there and the hand had no other way
    to say WHICH file. The marker number is that way, exactly as the place
    hand already addresses files."""
    from libs.files.repo import FilesRepository

    async with ctx.container() as req:
        files = await req.get(FilesRepository)
        record = await files.by_id(file_no)
    if record is None or not record.telegram_file_id:
        return None
    # IDOR belt: a by-number read reaches ONLY the current girl's files. The
    # answer for a foreign (or girl-less) context is byte-identical to «no
    # such file», so numbers cannot be enumerated across topics.
    if ctx.contact_id is None or record.contact_id != ctx.contact_id:
        logger.warning(
            "read_file_foreign_marker_refused",
            file_no=file_no,
            telegram_id=ctx.telegram_id,
            surface=ctx.surface,
        )
        return None
    return record.telegram_file_id


def _refuse_second_look(ctx: ToolContext, file_id: str | None) -> ToolResult | None:
    """Refuse a SECOND read of the same file in one turn, or record the first.

    The cap is per-FILE, not per-turn: a turn that legitimately carries two
    different documents reads both. What it stops is the loop where a model
    dissatisfied with an answer asks the same question again, which C32 proved
    returns the same misreading at twice the price."""
    if file_id is None:
        return None
    if file_id in ctx.signals.read_file_ids:
        logger.info(
            "read_file_second_look_refused",
            telegram_id=ctx.telegram_id,
            surface=ctx.surface,
        )
        return {"content": [{"type": "text", "text": _ALREADY_READ}]}
    ctx.signals.read_file_ids.add(file_id)
    return None


def _error(text: str) -> ToolResult:
    return {"content": [{"type": "text", "text": text}], "is_error": True}


async def _requested_file_id(
    ctx: ToolContext, args: dict[str, Any]
) -> str | None | ToolResult:
    """The telegram file id this call reads: a model-named `[file fNN]` number
    (resolved from storage) wins over the turn's own attachment; no number →
    the turn's file. A bad or unknown number is a LOUD ToolResult error."""
    raw_no = args.get("file")
    if raw_no is None:
        return ctx.file_id
    try:
        file_no = int(str(raw_no))
    except ValueError:
        return _error(f"'{raw_no}' is not a file number")
    file_id = await _marker_file_id(ctx, file_no)
    if file_id is None:
        return _error(f"no stored file {file_no} — check the [file fNN] marker number")
    return file_id


async def _apply_passport_checks(
    service: Any,
    *,
    facts: Any,
    payload: dict[str, Any],
    read_prompt: str,
    file_id: str | None,
    telegram_id: int,
    surface: Surface,
) -> None:
    """Passport-only extras: MRZ arithmetic (+ ONE named re-read when it fails —
    C32 proved a systematic misread repeats, so the cap is one) and the
    code-computed relative-date facts. Mutates `payload` in place."""
    mrz = _mrz_checks(facts.fields)
    if mrz["present"] and not mrz["all_ok"]:
        logger.info(
            "read_file_mrz_reread",
            failing=_failing_members(mrz),
            telegram_id=telegram_id,
        )
        again = await service.read(
            telegram_id=telegram_id,
            prompt=read_prompt + _REREAD_SUFFIX.format(failing=_failing_members(mrz)),
            file_id=file_id,
            surface=surface,
        )
        again_mrz = _mrz_checks(again.fields)
        if again_mrz["all_ok"]:
            # The second reading validates — it replaces the first entirely.
            facts, mrz = again, again_mrz
            payload |= {
                "doc_type": facts.doc_type,
                "fields": facts.fields,
                "structured": facts.structured,
                "parse_ok": facts.parse_ok,
            }
    payload["mrz_checks"] = mrz
    checks = passport_date_checks(facts.fields, today=business_today())
    if checks is not None:
        # fix-1 #2: relative-date facts computed by CODE — the brain
        # STATES them, never computes (models fail temporal arithmetic).
        payload["date_checks"] = dataclasses.asdict(checks)


async def _run(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    resolved = await _requested_file_id(ctx, args)
    if isinstance(resolved, dict):
        return resolved
    file_id = resolved
    if (refusal := _refuse_second_look(ctx, file_id)) is not None:
        return refusal
    if ctx.on_stage is not None:
        ctx.on_stage("reading")  # 👀 ladder icon while vision reads (fix-2 §4.11A)
    # Resolve from the APP parent container — NEVER the closed REQUEST
    # sub-container (the MCP1 lesson; reuse §8).
    service = await ctx.container.get(DocumentReaderService)
    surface = ctx.surface or Surface.DOCUMENT_READER
    # vision-speed §4.2: on the manager surface the EYE's contract is fixed by
    # code (verbatim perception, per-type JSON). The model-supplied `prompt`
    # stays in the schema and in the logs, but it no longer shapes the read —
    # lab/doctor keep the neutral preamble + their caller prompt untouched.
    model_prompt = str(args.get("prompt", ""))
    read_prompt = model_prompt
    if surface is Surface.MANAGER_ANALYSES:
        read_prompt = perception_prompt_for(_perception_mime(ctx.file_kind))
        logger.info(
            "read_file_perception_prompt",
            telegram_id=ctx.telegram_id,
            file_kind=ctx.file_kind,
            model_prompt=model_prompt,
        )
    facts = None
    if surface is Surface.MANAGER_ANALYSES and file_id is not None:
        # vision-speed §4.6: CODE started this read at CAPTURE time, in parallel
        # with the brain's first thought — claim it instead of starting a second.
        # A miss (restart, eviction, crash) is byte-identical to reading live.
        prefetcher = await ctx.container.get(VisionPrefetchService)
        facts = await prefetcher.claim(file_id)
    if facts is None:
        facts = await service.read(
            telegram_id=ctx.telegram_id,
            prompt=read_prompt,
            file_id=file_id,
            surface=surface,
        )
    payload: dict[str, Any] = {
        "doc_type": facts.doc_type,
        "fields": facts.fields,
        "structured": facts.structured,
        "parse_ok": facts.parse_ok,
    }
    if facts.doc_type == "passport":
        await _apply_passport_checks(
            service,
            facts=facts,
            payload=payload,
            read_prompt=read_prompt,
            file_id=file_id,
            telegram_id=ctx.telegram_id,
            surface=surface,
        )
    return {
        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]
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
