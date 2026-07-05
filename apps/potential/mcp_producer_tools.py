"""The producer's write tools (1c §4.5) — the brain conducts, CODE keeps the
deterministic seatbelts. Self-registering on import (template: lab/mcp_tools);
surface-gated to MANAGER_ANALYSES only.

Seatbelts live HERE, not in the brain: no-second-active-send (fold check),
donor age on passport DOB (else anketa age), lab must be an active registry
row. A refusal is a NORMAL text result the brain relays (`is_error` unset).
Deps are resolved by opening a FRESH request sub-container (C15 / MCP1
lesson) — never a captured closed container. `ToolSignals` is never touched:
the ✅ toast is the brain's pre-composed [[TOAST: …]], flashed on press."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from typing import Any, get_args

import structlog

from apps.potential.common.constants import DONOR_AGE_MAX_INCLUSIVE
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.repositories.lab_partners_reader import LabPartnersReader
from apps.potential.repositories.passport_repo import DOC_TYPES, PassportRepository
from apps.potential.repositories.protocols import EventWriter
from apps.potential.services.identity_search import IdentitySearchService
from apps.potential.services.passport_service import PassportApplyService
from apps.potential.services.protocols import CardFetcher, ProgramTypeSetter
from apps.potential.services.track_state.effective_program import is_donor_rejected
from libs.core.timezone import business_today
from libs.files.repo import FilesRepository
from libs.lab_link import LabDispatcher, LabLinkProgram, LabNotLoadedError
from libs.llm.mcp.registry import (
    AssistantTool,
    ToolContext,
    ToolResult,
    all_tools,
    register_tool,
)
from libs.models.age import age_from_dob
from libs.models.enums import Surface

logger = structlog.get_logger(__name__)

# Derived from the port Literal — adding a 4th program is ONE edit in
# libs/lab_link (a drift-lock pins the app enums to the same set).
_PROGRAMS: list[str] = list(get_args(LabLinkProgram.__value__))
_DONOR_PROGRAMS = frozenset({"donor", "surrogate_donor"})

_SEND_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "contact_id": {"type": "integer"},
        "lab_id": {"type": "integer", "description": "an ACTIVE lab from LABS:"},
        "program": {"enum": _PROGRAMS},
        "appointment_date": {
            "type": "string",
            "description": "when she goes to the lab, ISO YYYY-MM-DD",
        },
        "passport_id": {
            "type": "integer",
            "description": "the contact_passports row from link_by_passport",
        },
        "note_uz": {
            "type": "string",
            "description": "the manager's note to the lab, Uzbek (omit if none)",
        },
        "full_ru": {"type": "string"},
        "full_uz": {"type": "string"},
    },
    "required": [
        "contact_id",
        "lab_id",
        "program",
        "appointment_date",
        "passport_id",
    ],
}

_LINK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "contact_id": {"type": "integer"},
        "surname": {"type": "string", "description": "AS PRINTED in the passport"},
        "given_name": {"type": "string"},
        "patronymic": {"type": "string"},
        "dob": {"type": "string", "description": "date of birth, ISO YYYY-MM-DD"},
        "passport_no": {"type": "string"},
        "doc_type": {"enum": sorted(DOC_TYPES)},
        "mrz": {"type": "string", "description": "the MRZ lines verbatim, if read"},
        "linked_contact_id": {
            "type": "integer",
            "description": "the OTHER contact this girl matches (from the ladder)",
        },
        "confirmed_same_name": {
            "type": "boolean",
            "description": "did the manager confirm 'same person' on screen B?",
        },
        "matched_on": {
            "type": "array",
            "items": {"type": "string"},
            "description": "which keys matched in the last search_identity",
        },
        "confidence": {
            "enum": ["exact", "partial"],
            "description": "exact = full №+ФИО+DOB auto-link; partial = confirmed",
        },
    },
    "required": ["contact_id", "surname", "given_name", "passport_no", "doc_type"],
}

_PROGRAM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "contact_id": {"type": "integer"},
        "program": {"enum": _PROGRAMS},
        "full_ru": {"type": "string"},
        "full_uz": {"type": "string"},
    },
    "required": ["contact_id", "program"],
}

_SEARCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "contact_id": {"type": "integer", "description": "the CURRENT girl"},
        "passport_no": {"type": "string"},
        "dob": {"type": "string", "description": "ISO YYYY-MM-DD"},
        "phone": {"type": "string"},
    },
    "required": ["contact_id", "passport_no"],
}


def _text(text: str) -> ToolResult:
    return {"content": [{"type": "text", "text": text}]}


def _error(text: str) -> ToolResult:
    return {"content": [{"type": "text", "text": text}], "is_error": True}


def _not_confirmed(ctx: ToolContext, tool: str) -> ToolResult | None:
    """№16a seatbelt: write tools run ONLY on the ✅ turn (the adapter sets
    `confirmed=True` there and nowhere else). Applied FIRST in every writer."""
    if not ctx.confirmed:
        logger.info(
            f"producer_tool_{tool}_refused",
            manager_id=ctx.telegram_id,
            reason="not confirmed",
        )
        return _error(
            "error: not confirmed — present a confirm screen and wait for ✅"
        )
    return None


def _parse_date(raw: object) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(str(raw))
    except (ValueError, TypeError):
        return None


def _donor_rejected_blocked(events: object) -> str | None:
    """The deterministic B10 gate (review [2]): after a 🥼🥼 donor rejection
    the donor programs stay blocked no matter what the brain tries."""
    if is_donor_rejected(events):  # type: ignore[arg-type]  # card.events list
        return "the 2nd doctor rejected her as a donor (medically final)"
    return None


def _donor_age_blocked(dob: date | None, contact_age: int | None) -> str | None:
    """The AUTHORITATIVE donor gate (design §4.5): passport DOB when present,
    else the stored anketa age. Returns the refusal reason or None."""
    age = age_from_dob(dob, today=business_today()) if dob is not None else contact_age
    if age is None:
        return "donor age unverifiable — need passport DOB or anketa age"
    if age > DONOR_AGE_MAX_INCLUSIVE:
        return f"donor age {age} exceeds the {DONOR_AGE_MAX_INCLUSIVE} limit"
    return None


async def _run_send_to_lab(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    logger.info(
        "producer_tool_send_to_lab_started", manager_id=ctx.telegram_id, args=args
    )
    if (refusal := _not_confirmed(ctx, "send_to_lab")) is not None:
        return refusal
    try:
        contact_id = int(args["contact_id"])
        lab_id = int(args["lab_id"])
        passport_id = int(args["passport_id"])
        program = str(args["program"])
    except (KeyError, ValueError, TypeError):
        return _error(
            "error: bad arguments — contact_id/lab_id/passport_id must "
            "be integers, program one of the enum values"
        )
    if program not in _PROGRAMS:
        # The MCP input_schema enum is advisory (never enforced server-side) —
        # gate here so a hallucinated program refuses instead of crashing.
        return _error(f"error: unknown program {program!r} — one of {_PROGRAMS}")
    appointment = _parse_date(args.get("appointment_date"))
    if appointment is None:
        return _error("error: appointment_date must be ISO YYYY-MM-DD")
    async with ctx.container() as req:
        fetcher = await req.get(CardFetcher)
        card = await fetcher.fetch_card(
            contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        # Seatbelt 1 — no second active send (idempotency, design §4.5).
        if card.analyses.kind is TrackBStageKind.ACTIVE:
            logger.info(
                "producer_tool_send_to_lab_refused",
                manager_id=ctx.telegram_id,
                contact_id=contact_id,
                reason="analyses stage already active",
            )
            return _text("refused: analyses stage already active")
        is_retake = card.analyses.kind in (
            TrackBStageKind.CLOSED_SUCCESS,
            TrackBStageKind.CLOSED_NEGATIVE,
        )
        # Seatbelt 2 — the passport row must exist; donor programs verify age.
        passports = await req.get(PassportRepository)
        row = await passports.get(passport_id)
        if row is None or row.contact_id != contact_id:
            # Ownership check: a stale/mistyped passport_id must never dispatch
            # ANOTHER girl's passport (review [1]).
            reason = (
                f"passport {passport_id} not found"
                if row is None
                else f"passport {passport_id} belongs to another contact"
            )
            logger.info(
                "producer_tool_send_to_lab_refused",
                manager_id=ctx.telegram_id,
                contact_id=contact_id,
                reason=reason,
            )
            return _text(f"refused: {reason}")
        if program in _DONOR_PROGRAMS:
            block = _donor_rejected_blocked(card.events) or _donor_age_blocked(
                row.dob, card.contact.age
            )
            if block is not None:
                logger.info(
                    "producer_tool_send_to_lab_refused",
                    manager_id=ctx.telegram_id,
                    contact_id=contact_id,
                    reason=block,
                )
                return _text(f"refused: {block}")
        # Seatbelt 3 — the lab must be an active registry row.
        labs = await req.get(LabPartnersReader)
        if not any(lab.id == lab_id for lab in await labs.active_labs()):
            logger.info(
                "producer_tool_send_to_lab_refused",
                manager_id=ctx.telegram_id,
                contact_id=contact_id,
                reason=f"lab {lab_id} unknown or inactive",
            )
            return _text(f"refused: lab {lab_id} unknown or inactive")
        note_uz = str(args.get("note_uz", "") or "")
        dispatcher = await req.get(LabDispatcher)
        try:
            send_id = await dispatcher.create_send(
                contact_id=contact_id,
                lab_id=lab_id,
                program=program,  # runtime-gated against _PROGRAMS above
                passport_file_id=row.telegram_file_id,
                passport_name=f"{row.surname} {row.given_name}",
                appointment_date=appointment,
                note_uz=note_uz,
            )
        except LabNotLoadedError:
            # Review [6]: the lab passed the LIVE-table seatbelt but is absent
            # from the lab side's boot-time registry snapshot (row inserted /
            # re-activated without a restart) — refuse cleanly, never crash.
            # The narrow type (raised BEFORE any insert) means a deep KeyError
            # from the post-commit snapshot/board path still propagates to the
            # mcp_tool_crashed choke point with its full traceback.
            logger.error(
                "producer_tool_send_lab_not_loaded",
                manager_id=ctx.telegram_id,
                contact_id=contact_id,
                lab_id=lab_id,
            )
            return _text(
                f"refused: lab {lab_id} is not loaded in the running bot "
                "(added after start?) — a bot restart is required"
            )
        try:
            events = await req.get(EventWriter)
            await events.append(
                contact_id=contact_id,
                event_type=EventType.SENT_TO_LAB,
                payload={
                    "send_id": send_id,
                    "lab_id": lab_id,
                    "program": program,
                    "appointment_date": appointment.isoformat(),
                    "is_retake": is_retake,
                    "passport_id": passport_id,
                    "full_ru": str(args.get("full_ru", "") or ""),
                    "full_uz": str(args.get("full_uz", "") or ""),
                    "note_uz": note_uz,
                },
                created_by=ctx.telegram_id,
            )
        except Exception:
            # Review [5]: the send ROW is already committed (and posted to the
            # lab board) — crashing here would make the brain/manager retry and
            # create a DUPLICATE send. Return success, page the topic loudly:
            # the girl's stage stays non-ACTIVE until reconciled by hand.
            logger.exception(
                "producer_tool_send_event_write_failed",
                manager_id=ctx.telegram_id,
                contact_id=contact_id,
                send_id=send_id,
                lab_id=lab_id,
            )
            return _text(
                f"sent: send_id={send_id} (event write failed — developers notified)"
            )
        if card.contact.program_type != program:
            # Review [10]: the dispatched program is authoritative — persist it
            # even if the brain forgot set_switch_program (the old picker wrote
            # it deterministically on every entry).
            setter = await req.get(ProgramTypeSetter)
            await setter.set_program_type(
                contact_id=contact_id,
                telegram_id=ctx.telegram_id,
                program_type=program,
            )
    logger.info(
        "producer_tool_send_to_lab_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        send_id=send_id,
        lab_id=lab_id,
        is_retake=is_retake,
    )
    return _text(f"sent: send_id={send_id}")


async def _run_link_by_passport(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    logger.info(
        "producer_tool_link_by_passport_started", manager_id=ctx.telegram_id, args=args
    )
    if (refusal := _not_confirmed(ctx, "link_by_passport")) is not None:
        return refusal
    if ctx.file_id is None:
        # design F4: the photo ref is CODE-supplied, never a model arg.
        return _text(
            "no passport file on this turn — ask the manager to resend the photo"
        )
    try:
        contact_id = int(args["contact_id"])
        surname = str(args["surname"])
        given_name = str(args["given_name"])
        passport_no = str(args["passport_no"])
        doc_type = str(args["doc_type"])
    except (KeyError, ValueError, TypeError):
        return _error(
            "error: bad arguments — surname/given_name/passport_no/"
            "doc_type are required"
        )
    if doc_type not in DOC_TYPES:
        return _error(f"error: unknown doc_type {doc_type!r}")
    linked_raw = args.get("linked_contact_id")
    try:
        # Validated BEFORE the passport transaction (review [8]) — a garbage
        # value must not crash AFTER the row is committed.
        linked_id = int(linked_raw) if linked_raw is not None else None
    except (ValueError, TypeError):
        return _error("error: linked_contact_id must be an integer")
    dob = _parse_date(args.get("dob"))
    if args.get("dob") and dob is None:
        # A PRESENT but unparseable dob must refuse (the brain re-asks), never
        # silently save dob=NULL — the donor gate would then run on the weaker
        # anketa age and a duplicate search would lose its DOB arm.
        return _error("error: dob must be ISO YYYY-MM-DD")
    async with ctx.container() as req:
        files = await req.get(FilesRepository)
        file_row = await files.by_telegram_file_id(ctx.file_id)
        if file_row is None:
            # The C20 capture should have written this row — a passport
            # persisted without its files/GCS linkage signals a capture bug;
            # proceed (the telegram_file_id still identifies the photo) but
            # never silently.
            logger.warning(
                "producer_link_passport_file_row_missing",
                manager_id=ctx.telegram_id,
                contact_id=contact_id,
                telegram_file_id=ctx.file_id,
            )
        apply_service = await req.get(PassportApplyService)
        passport_id, mrz_ok = await apply_service.apply(
            contact_id=contact_id,
            surname=surname,
            given_name=given_name,
            patronymic=str(args["patronymic"]) if args.get("patronymic") else None,
            dob=dob,
            passport_no=passport_no,
            doc_type=doc_type,  # type: ignore[arg-type]  # validated above
            mrz=str(args["mrz"]) if args.get("mrz") else None,
            telegram_file_id=ctx.file_id,
            file_row_id=file_row.id if file_row is not None else None,
            created_by=ctx.telegram_id,
        )
        if linked_id is not None:
            events = await req.get(EventWriter)
            await events.append(
                contact_id=contact_id,
                event_type=EventType.CONTACT_LINK_SUSPECTED,
                payload={
                    "other_contact_id": linked_id,
                    "matched_on": [str(k) for k in args.get("matched_on") or []],
                    "confidence": str(args.get("confidence", "partial")),
                    "confirmed": bool(args.get("confirmed_same_name")),
                    "passport_id": passport_id,
                },
                created_by=ctx.telegram_id,
            )
    logger.info(
        "producer_tool_link_by_passport_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        passport_id=passport_id,
        mrz_ok=mrz_ok,
        linked_contact_id=args.get("linked_contact_id"),
    )
    result = f"passport_id={passport_id}"
    if mrz_ok is False:
        result += "; mrz_ok=false — show ⚠️ MRZ mismatch on the confirm"
    return _text(result)


async def _run_set_switch_program(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    logger.info(
        "producer_tool_set_switch_program_started",
        manager_id=ctx.telegram_id,
        args=args,
    )
    if (refusal := _not_confirmed(ctx, "set_switch_program")) is not None:
        return refusal
    try:
        contact_id = int(args["contact_id"])
        program = str(args["program"])
    except (KeyError, ValueError, TypeError):
        return _error("error: bad arguments — contact_id (int) + program required")
    if program not in _PROGRAMS:
        # Same advisory-schema gate as send_to_lab — an out-of-enum program
        # must never be PERSISTED by set_program_type.
        return _error(f"error: unknown program {program!r} — one of {_PROGRAMS}")
    async with ctx.container() as req:
        if program in _DONOR_PROGRAMS:
            passports = await req.get(PassportRepository)
            latest = await passports.latest_for_contact(contact_id)
            fetcher = await req.get(CardFetcher)
            card = await fetcher.fetch_card(
                contact_id=contact_id, telegram_id=ctx.telegram_id
            )
            reason = _donor_rejected_blocked(card.events) or _donor_age_blocked(
                latest.dob if latest is not None else None, card.contact.age
            )
            if reason is not None:
                logger.info(
                    "producer_tool_set_switch_program_refused",
                    manager_id=ctx.telegram_id,
                    contact_id=contact_id,
                    reason=reason,
                )
                return _text(f"refused: {reason}")
        setter = await req.get(ProgramTypeSetter)
        await setter.set_program_type(
            contact_id=contact_id,
            telegram_id=ctx.telegram_id,
            program_type=program,
        )
    logger.info(
        "producer_tool_set_switch_program_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        program=program,
    )
    return _text(f"program set: {program}")


async def _run_search_identity(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    logger.info(
        "producer_tool_search_identity_started", manager_id=ctx.telegram_id, args=args
    )
    try:
        contact_id = int(args["contact_id"])
        passport_no = str(args["passport_no"])
    except (KeyError, ValueError, TypeError):
        return _error("error: bad arguments — contact_id (int) + passport_no required")
    dob = _parse_date(args.get("dob"))
    if args.get("dob") and dob is None:
        # Same strictness as link_by_passport — a silently-dropped dob arm
        # can turn a real duplicate into "no matches" with zero trace.
        return _error("error: dob must be ISO YYYY-MM-DD")
    async with ctx.container() as req:
        service = await req.get(IdentitySearchService)
        found = await service.search(
            passport_no=passport_no,
            dob=dob,
            phone=str(args["phone"]) if args.get("phone") else None,
            exclude_contact_id=contact_id,
        )
    logger.info(
        "producer_tool_search_identity_completed",
        manager_id=ctx.telegram_id,
        contact_id=contact_id,
        found=len(found),
    )
    if not found:
        return _text("no matches")
    payload = [
        {**asdict(c), "dob": c.dob.isoformat() if c.dob else None} for c in found
    ]
    return _text(json.dumps(payload, ensure_ascii=False))


def register() -> None:
    existing = {t.name for t in all_tools()}
    manager_surface = frozenset({Surface.MANAGER_ANALYSES})
    tools = (
        AssistantTool(
            name="search_identity",
            description=(
                "Search for an existing girl with the same passport №, date of "
                "birth or phone (incl. the archive). REQUIRED after every "
                "successful passport read, BEFORE the confirm. Read-only."
            ),
            input_schema=_SEARCH_SCHEMA,
            roles=frozenset(),
            run=_run_search_identity,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="link_by_passport",
            description=(
                "Save the read passport for this girl: inserts the passport row, "
                "updates her name + date of birth, verifies the MRZ check digits. "
                "Pass linked_contact_id (+ matched_on, confidence, "
                "confirmed_same_name) when the identity ladder found the same "
                "person. Call on ✅ BEFORE send_to_lab."
            ),
            input_schema=_LINK_SCHEMA,
            roles=frozenset(),
            run=_run_link_by_passport,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="send_to_lab",
            description=(
                "Dispatch the girl to a lab: creates the lab send (her card "
                "appears on the lab board) and records the SENT_TO_LAB event. "
                "Code verifies: no active analyses stage, donor age, the lab is "
                "active. A 'refused: …' answer is a normal result — relay it."
            ),
            input_schema=_SEND_SCHEMA,
            roles=frozenset(),
            run=_run_send_to_lab,
            surfaces=manager_surface,
        ),
        AssistantTool(
            name="set_switch_program",
            description=(
                "Set or switch the girl's program (surrogate / surrogate_donor / "
                "donor). Code blocks donor programs when her age exceeds the "
                "limit (passport DOB first, else anketa age)."
            ),
            input_schema=_PROGRAM_SCHEMA,
            roles=frozenset(),
            run=_run_set_switch_program,
            surfaces=manager_surface,
        ),
    )
    for tool in tools:
        if tool.name not in existing:
            register_tool(tool)


register()
