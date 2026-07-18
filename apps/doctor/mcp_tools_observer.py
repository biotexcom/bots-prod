"""The observer's relay + deep-read hands (f7 §4.3/§4.4) — own file, the
`mcp_tools_donor.py` size-gate precedent; self-registers on import.

`propose_relay` is NOT confirm-gated: it CREATES the confirm surface — the
fate row is inserted BEFORE the post (G4: an insert failure logs to the error
topic and the proposal STILL posts, human first), the preview carries the
EXACT outgoing text with the resolved files attached (locked rule 9 — a wrong
guess is visible before ✅) and the engine's 3-button keyboard. The brain then
replies `[[SILENT: proposal posted]]` — a silent pass never reaches the fate
hook, so no duplicate row is inserted; the press handler finds a tool-raised
proposal through its `latest_pending` fallback.

`read_case_file` is the deep read for the unforeseen (STATE deviations stay
the 95% path): a stored case file by NUMBER through the existing vision route.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import structlog

from apps.doctor.config import DoctorRegistry
from apps.doctor.mcp_tools import _error, _file_ids_by_no, _text
from apps.doctor.models.enums import DoctorDutyKind
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from apps.doctor.services.speakers import resolve_speaker
from libs.core.errors import ContactNotFoundError
from libs.files.repo import FilesRepository
from libs.flows.brain_dialog import confirm_keyboard
from libs.flows.observer_proposals import (
    DesignatedPresser,
    ObserverProposalKind,
    ObserverProposalsRepo,
    PressClass,
    PresserCriterion,
    ProposalConfidence,
    ProposalRow,
    RelayOutPayload,
    build_strip_keyboard_cb,
)
from libs.llm.engine.claude_process_manager import MODEL_SONNET
from libs.llm.engine.document_reader import DocumentReaderService
from libs.llm.mcp.registry import (
    AssistantTool,
    MessageId,
    ToolContext,
    ToolResult,
    all_tools,
    register_tool,
)
from libs.models.enums import Surface
from libs.repositories.protocols import ContactByIdReader, ManagerAuthChecker
from libs.telegram.group_sender import GroupSender
from libs.telegram.media_albums import post_file_albums
from libs.templates.observer import ObserverTemplates

if TYPE_CHECKING:
    from apps.doctor.models.case import DoctorCase
    from apps.doctor.models.snapshot import DoctorCaseSnapshot

logger = structlog.get_logger(__name__)

_ANSWERS_REF_RE = re.compile(r"^[pm]\d+$")

_PROPOSE_RELAY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "recipient": {
            "type": "string",
            "enum": ["manager", "lab"],
            "description": "who the message must reach",
        },
        "text": {
            "type": "string",
            "description": (
                "the outgoing text in the RECIPIENT's language (Uzbek Latin "
                "for the lab; Russian for the manager)"
            ),
        },
        "text_ru": {
            "type": "string",
            "description": (
                "the Russian mirror shown in the doctor-topic preview "
                "(equals `text` when recipient='manager')"
            ),
        },
        "file_nos": {
            "type": "array",
            "items": {"type": "integer"},
            "description": "case file NUMBERS to attach (may be empty)",
        },
        "answers_ref": {
            "type": "string",
            "description": (
                "when answering an open question: the [p<id>]/[m<id>] token "
                "copied VERBATIM from the STATE `open questions:` line"
            ),
        },
        "author_message_id": {
            "type": "integer",
            "description": (
                "the #id of the INPUT line whose words this relay carries — "
                "copy it verbatim, never invent it"
            ),
        },
        "press_class": {
            "type": "string",
            "enum": ["qa", "instruction"],
            "description": (
                "qa: the author confirms his own words travel; instruction: a "
                "medical instruction the duty doctor confirms"
            ),
        },
        "press_rationale": {
            "type": "string",
            "description": "one short line naming why that press_class",
        },
    },
    "required": [
        "recipient",
        "text",
        "text_ru",
        "file_nos",
        "author_message_id",
        "press_class",
    ],
}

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


def _observer_surface(registry: DoctorRegistry, case: DoctorCase) -> str:
    """The fate-table surface tag (doctor_1st/doctor_2nd) from the case's own
    routed duty — the `_rights` resolution shape."""
    row = (
        registry.duty_for(case.doctor_id, case.group_db_id)
        if case.group_db_id is not None
        else None
    ) or registry.duty_row_for_doctor(case.doctor_id)
    if row is not None and row.duty is DoctorDutyKind.DONOR_VERDICT:
        return "doctor_2nd"
    return "doctor_1st"


@dataclass(frozen=True, slots=True)
class _RelayArgs:
    """The validated propose_relay input (the refusal branches live in
    `_validate_relay` so the raise seam below stays flat)."""

    recipient: str
    text: str
    text_ru: str
    file_nos: list[int]
    file_ids: list[str]
    answers_ref: str | None
    author_id: int  # the cited author's telegram id (resolved from ctx.speakers)
    press_class: PressClass  # f8a §4.1 (typed — reviewer finding, post-work)
    press_rationale: str | None


def _validate_relay(
    args: dict[str, Any], ctx: ToolContext, by_no: dict[int, str]
) -> _RelayArgs | ToolResult:
    recipient = str(args.get("recipient", ""))
    if recipient not in ("manager", "lab"):
        return _refuse(
            "propose_relay",
            "bad recipient",
            "refused: recipient must be 'manager' or 'lab'",
            ctx,
        )
    answers_ref = args.get("answers_ref")
    if answers_ref is not None and not _ANSWERS_REF_RE.match(str(answers_ref)):
        return _refuse(
            "propose_relay",
            "bad answers_ref",
            "refused: answers_ref must be the [p<id>]/[m<id>] token copied "
            "verbatim from the STATE `open questions:` line, e.g. p12 or m345",
            ctx,
        )
    file_nos = [
        n for n in args.get("file_nos", []) if isinstance(n, int) and n is not True
    ]
    for no in file_nos:
        if no not in by_no:
            return _refuse(
                "propose_relay", "unknown file_no", _unknown_no_text(no, by_no), ctx
            )
    text = str(args.get("text", "")).strip()
    if not text:
        return _refuse(
            "propose_relay", "empty text", "refused: the outgoing text is empty", ctx
        )
    try:
        press_class = PressClass(str(args.get("press_class", "")))
    except ValueError:
        # The input_schema enum is descriptive metadata only — nothing upstream
        # rejects an out-of-enum string (reviewer finding, post-work).
        return _refuse(
            "propose_relay",
            "bad press_class",
            "refused: press_class must be 'qa' (the author confirms his own "
            "words travel) or 'instruction' (the duty doctor confirms)",
            ctx,
        )
    author_raw = args.get("author_message_id")
    author_id = (
        (ctx.speakers or {}).get(MessageId(author_raw))
        if isinstance(author_raw, int) and not isinstance(author_raw, bool)
        else None
    )
    if author_id is None:
        return _refuse(
            "propose_relay",
            "unknown author_message_id",
            "refused: author_message_id must be the #id of an INPUT line you "
            "actually saw — copy it verbatim",
            ctx,
        )
    rationale = args.get("press_rationale")
    return _RelayArgs(
        recipient=recipient,
        text=text,
        text_ru=str(args.get("text_ru", "")).strip() or text,
        file_nos=file_nos,
        file_ids=[by_no[n] for n in file_nos],
        answers_ref=str(answers_ref) if answers_ref is not None else None,
        author_id=int(author_id),
        press_class=press_class,
        press_rationale=str(rationale) if isinstance(rationale, str) else None,
    )


async def _require_assigned_manager(
    ctx: ToolContext, case: DoctorCase
) -> ToolResult | str:
    """G7: resolve the girl's manager NOW — none → the brain must ask in words
    instead of raising a dead relay. Returns the manager's display name (f8b R2:
    the relay-preview header NAMES the manager); a refusal `ToolResult` when she
    has none."""
    contacts = await ctx.container.get(ContactByIdReader)
    try:
        contact = await contacts.get_by_id(case.contact_id)
    except ContactNotFoundError:
        contact = None
    if contact is None or contact.assigned_to is None:
        return _refuse(
            "propose_relay",
            "no assigned manager",
            "refused: this girl has no assigned manager — raise a clarify "
            "question in the topic instead of a relay",
            ctx,
        )
    checker = await ctx.container.get(ManagerAuthChecker)
    manager = await checker.get_by_telegram_id(contact.assigned_to)
    return manager.pseudonym if manager is not None else str(contact.assigned_to)


async def _relay_presser(
    ctx: ToolContext, registry: DoctorRegistry, case: DoctorCase, valid: _RelayArgs
) -> tuple[DesignatedPresser, PresserCriterion] | ToolResult:
    """WHO the relay's buttons wait for (f8a §4.1): an `instruction` relay is
    pressed by the case duty doctor; a `qa` relay by its cited AUTHOR (resolved
    to a name+role via `resolve_speaker` — a manager/owner is a legal author)."""
    if valid.press_class is PressClass.INSTRUCTION:
        row = (
            registry.duty_for(case.doctor_id, case.group_db_id)
            if case.group_db_id is not None
            else None
        ) or registry.duty_row_for_doctor(case.doctor_id)
        if row is None:
            return _refuse(
                "propose_relay",
                "no duty",
                "refused: registry mis-seed — the case doctor holds no duty "
                "(developers notified)",
                ctx,
            )
        presser = DesignatedPresser(
            telegram_id=row.doctor_telegram_id, role="doctor", name=row.doctor_full_name
        )
        return presser, PresserCriterion.DOCTOR_DECISION
    # qa: the cited author confirms his own words travel. ManagerAuthChecker is
    # REQUEST-scoped, so open a request scope (board/__init__.py:96 precedent).
    async with ctx.container() as request:
        reg_repo = await request.get(DoctorRegistryRepository)
        checker = await request.get(ManagerAuthChecker)
        speaker = await resolve_speaker(
            registry,
            reg_repo,
            checker,
            tg_group_id=_group_id(registry, case),
            group_db_id=case.group_db_id or 0,
            telegram_id=valid.author_id,
        )
    if speaker is None:
        return _refuse(
            "propose_relay",
            "author not resolvable",
            "refused: author_message_id must be the #id of an INPUT line you "
            "actually saw — copy it verbatim",
            ctx,
        )
    presser = DesignatedPresser(
        telegram_id=valid.author_id, role=speaker.role.value, name=speaker.name
    )
    return presser, PresserCriterion.AUTHOR_RELAY


async def _send_relay_files(
    sender: GroupSender,
    chat_id: int,
    thread_id: int,
    file_ids: list[str],
    kind_by_id: Mapping[str, str],
) -> list[int]:
    """Attach the relay's resolved files under the proposal as native albums
    (f8b §4.9: photos+videos in one album, documents in their own, videos ride
    natively — closing the old preview's documents-only gap). Returns every
    posted album message id."""
    pairs = [(fid, kind_by_id.get(fid, "document")) for fid in file_ids]
    return await post_file_albums(sender, chat_id, thread_id, pairs)


async def _stamp_posted_relay(  # noqa: PLR0913 — the post-side bookkeeping bundle
    proposals: ObserverProposalsRepo,
    sender: GroupSender,
    *,
    pid: int | None,
    prev: ProposalRow | None,
    posted_msg_id: int,
    chat_id: int,
    thread_id: int,
    file_ids: list[str],
    kind_by_id: Mapping[str, str],
    surface: str,
) -> None:
    """Post the relay's files as albums, then (when the fate row exists) stamp
    the proposal msg id + album ids and supersede the previous pending relay."""
    album_ids = await _send_relay_files(
        sender, chat_id, thread_id, file_ids, kind_by_id
    )
    if pid is None:
        return
    await proposals.set_msg_id(pid, posted_msg_id)
    if album_ids:
        await proposals.record_album_msg_ids(pid, album_ids)
    if prev is not None:
        await _supersede_prev_relay(
            proposals, prev, pid, sender=sender, chat_id=chat_id, surface=surface
        )


async def _supersede_prev_relay(
    proposals: ObserverProposalsRepo,
    prev: ProposalRow,
    pid: int,
    *,
    sender: GroupSender,
    chat_id: int,
    surface: str,
) -> None:
    """f8a §4.4: mark the previous pending relay superseded and strip its
    keyboard immediately (the paced GroupSender; a failed strip is tolerated)."""
    await proposals.mark_superseded(prev.id, pid)
    if prev.proposal_msg_id is not None:
        await build_strip_keyboard_cb(sender, chat_id)(prev.proposal_msg_id)
    logger.info(
        "observer_proposal_superseded",
        pid=prev.id,
        superseded_by=pid,
        kind=ObserverProposalKind.RELAY_OUT.value,
        surface=surface,
    )


async def _run_propose_relay(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    resolved = await _case_and_snapshot(ctx, "propose_relay")
    if not isinstance(resolved, tuple):
        return resolved
    case, snapshot = resolved
    valid = _validate_relay(args, ctx, _file_ids_by_no(snapshot))
    if not isinstance(valid, _RelayArgs):
        return valid
    manager_name = ""
    if valid.recipient == "manager":
        resolved_manager = await _require_assigned_manager(ctx, case)
        if not isinstance(resolved_manager, str):
            return resolved_manager  # the refusal
        manager_name = resolved_manager

    registry = await ctx.container.get(DoctorRegistry)
    presser_result = await _relay_presser(ctx, registry, case, valid)
    if not isinstance(presser_result, tuple):
        return presser_result
    presser, criterion = presser_result
    proposals = await ctx.container.get(ObserverProposalsRepo)
    kind_by_id = {
        ref.file_id: ref.kind for rnd in snapshot.rounds for ref in rnd.file_refs
    }
    header = (
        ObserverTemplates.relay_preview_to_manager(manager_name)
        if valid.recipient == "manager"
        else ObserverTemplates.relay_preview_to_lab()
    )
    body = f"{header}\n{valid.text_ru}"
    if valid.recipient == "lab" and valid.text != valid.text_ru:
        body = f"{body}\n\n{valid.text}"
    payload = RelayOutPayload.model_validate(
        {
            "recipient": valid.recipient,
            "text": valid.text,
            "text_ru": valid.text_ru,
            "file_nos": valid.file_nos,
            "file_ids": valid.file_ids,
            "file_kinds": [kind_by_id.get(fid, "document") for fid in valid.file_ids],
            "answers_ref": valid.answers_ref,
            "press_class": valid.press_class.value,
            "body": body,
        }
    )
    chat_id = _group_id(registry, case)
    surface = _observer_surface(registry, case)
    # f8a §4.4: a newer relay proposal supersedes the topic's pending one — its
    # keyboard is stripped the moment this one posts (resolve BEFORE the insert).
    prev = await proposals.pending_of_kind(
        chat_id, case.topic_thread_id, ObserverProposalKind.RELAY_OUT
    )
    pid: int | None = None
    try:
        # G4 insert-before-post; a failed insert still posts (human first) —
        # that raise's fate is the documented unrecordable residual.
        pid = await proposals.insert_raise(
            contact_id=case.contact_id,
            surface=surface,
            chat_id=chat_id,
            thread_id=case.topic_thread_id,
            kind=ObserverProposalKind.RELAY_OUT,
            confidence=ProposalConfidence.CONFIDENT,
            summary=valid.text_ru.splitlines()[0][:200],
            payload=payload,
            trigger_span=None,
            model=MODEL_SONNET,
            designated_presser=presser,
            presser_criterion=criterion,
            presser_rationale=valid.press_rationale,
        )
    except Exception:
        logger.exception(
            "observer_fate_write_failed", case_id=case.id, tool="propose_relay"
        )

    sender = await ctx.container.get(GroupSender)
    thread_id = case.topic_thread_id or 0
    posted = await sender.send_message(
        chat_id,
        message_thread_id=thread_id,
        text=body,
        reply_markup=confirm_keyboard(),
    )
    await _stamp_posted_relay(
        proposals,
        sender,
        pid=pid,
        prev=prev,
        posted_msg_id=posted.message_id,
        chat_id=chat_id,
        thread_id=thread_id,
        file_ids=valid.file_ids,
        kind_by_id=kind_by_id,
        surface=surface,
    )
    logger.info(
        "observer_proposal_raised",
        pid=pid,
        kind=ObserverProposalKind.RELAY_OUT.value,
        case_id=case.id,
        contact_id=case.contact_id,
        recipient=valid.recipient,
        files=len(valid.file_ids),
    )
    return _text(f"proposed: id={pid if pid is not None else 'unrecorded'}")


def _group_id(registry: DoctorRegistry, case: DoctorCase) -> int:
    row = (
        registry.duty_for(case.doctor_id, case.group_db_id)
        if case.group_db_id is not None
        else None
    ) or registry.duty_row_for_doctor(case.doctor_id)
    return row.tg_group_id if row is not None else 0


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
    """Register both observer tools on import (idempotent — global registry)."""
    if not any(t.name == "propose_relay" for t in all_tools()):
        register_tool(
            AssistantTool(
                name="propose_relay",
                description=(
                    "Raise a RELAY proposal in the doctor topic: the exact "
                    "outgoing text for the manager or the lab, with case files "
                    "attached by NUMBER. Not confirm-gated — this call CREATES "
                    "the confirm surface; after it answers, reply "
                    "[[SILENT: proposal posted]]."
                ),
                input_schema=_PROPOSE_RELAY_SCHEMA,
                roles=frozenset(),
                run=_run_propose_relay,
                surfaces=frozenset({Surface.DOCTOR_OPERATOR}),
            )
        )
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
