"""The ONE shared vision service — the caller of the `VisionReader` port (ports &
adapters, design §4 / reuse §1.4/§3; fix-2b §4.2 per-read routing).

Every surface (manager passport/receipts, lab forms, doctor documents) reads
documents through this one service → one entry point, never a per-surface copy.
It resolves the `FileRef` from the CODE-supplied `file_id` (the MCP tool passes
its `ctx.file_id`), then picks the reader ORDER per
file via `route_vision_read` (mime → known label → surface): `GeminiVisionReader`
(a flat Vertex call on `gs://` — no Claude session) and `ClaudeVisionReader` (the
Sonnet 5 document-reader manager, the ONLY path that runs a `remember=False`
session and the video montage). Whichever is not primary is the fallback. This
service runs no session itself.

Neither provider guarantees clean JSON → defensive parse: strip ```json fences,
find the JSON object, `json.loads`; on ANY failure return a structured
`unreadable` fact — never crash, never a silent empty success.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

import structlog

from libs.models.enums import LlmProvider, Surface
from libs.vision.errors import InfraErrorCause, VisionErrorSource
from libs.vision.reader import FileRef
from libs.vision.route import VisionRoute, route_vision_read

if TYPE_CHECKING:
    from collections.abc import Mapping

    from google.genai import types
    from redis.asyncio import Redis

    from libs.files.repo import FilesRepository
    from libs.vision.escalation import VisionEscalator
    from libs.vision.reader import VisionReader

logger = structlog.get_logger(__name__)

# `doc_type` is open (model-supplied) EXCEPT this one control-flow sentinel —
# a failed read. Named so the fallback/dead-letter/paging branches below cannot
# diverge on a typo (a mistyped literal would route a failed read as a success).
UNREADABLE: Final = "unreadable"


# The "serious → immediately" categories (foundation §11-12).
_CLAUDE_CAUSES: Final[frozenset[InfraErrorCause]] = frozenset(
    {InfraErrorCause.CLAUDE_STREAM, InfraErrorCause.CREDIT, InfraErrorCause.AUTH}
)

# The error-topic source namespace per reader provider (fix-2b §4.2) — so the
# degradation page names the eye the ROUTE picked, not a hardcoded provider.
_SOURCE_OF: Final[Mapping[LlmProvider, VisionErrorSource]] = {
    LlmProvider.GEMINI: VisionErrorSource.GEMINI,
    LlmProvider.CLAUDE: VisionErrorSource.CLAUDE,
}


@dataclass(frozen=True, slots=True)
class DocumentFacts:
    doc_type: str
    fields: dict[str, str] = field(default_factory=dict)
    structured: dict[str, Any] = field(default_factory=dict)  # full parsed object
    parse_ok: bool = False
    raw: str = ""
    # 1d §D-4.14: the infra failure cause carried OUT of the adapters; None =
    # business-unreadable (stays a WARNING, owner F4).
    infra_error: InfraErrorCause | None = None

    @classmethod
    def unreadable(
        cls, *, cause: InfraErrorCause | None = None, raw: str = ""
    ) -> DocumentFacts:
        """The ONE unreadable constructor (owner proposal #4 — was 10
        duplicated construction sites across the 3 vision files)."""
        return cls(doc_type=UNREADABLE, parse_ok=False, raw=raw, infra_error=cause)


def _extract_json_block(text: str) -> str:
    """Strip a ```json … ``` (or bare ```) fence, else take the outermost
    {...} span. Returns "" when no object-looking span exists."""
    stripped = text.strip()
    if "```" in stripped:
        # take the content of the first fenced block
        inner = stripped.split("```", 2)
        if len(inner) >= 2:
            body = inner[1]
            body = body.removeprefix("json").strip()
            stripped = body
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end == -1 or end < start:
        return ""
    return stripped[start : end + 1]


def _facts_from_dict(data: dict[str, Any], raw: str) -> DocumentFacts:
    doc_type = str(data.get("doc_type") or "unknown")
    raw_fields = data.get("fields")
    fields = (
        {str(k): str(v) for k, v in raw_fields.items()}
        if isinstance(raw_fields, dict)
        else {}
    )
    return DocumentFacts(
        doc_type=doc_type,
        fields=fields,
        structured=data,  # the full object — forms need nested analyses[]
        parse_ok=True,
        raw=raw,
    )


def parse_document_reply(text: str) -> DocumentFacts:
    # raw_decode-first (1c §4.12): parse the FIRST complete FACTS-SHAPED object
    # and ignore any tail (a second object / stray brace would make the
    # outermost-braces span below swallow the garbage — 5/61 real spike
    # replies did). Facts-shaped = carries "doc_type" or "fields"; a stray
    # leading snippet (an echoed example, a {"note": …}) is skipped so it can
    # never masquerade as a successful read (silent-failure review [4]).
    decoder = json.JSONDecoder()
    start = text.find("{")
    while start != -1:
        try:
            data, _end = decoder.raw_decode(text[start:])
        except ValueError:
            data = None
        if isinstance(data, dict) and ("doc_type" in data or "fields" in data):
            return _facts_from_dict(data, text)
        start = text.find("{", start + 1)
    block = _extract_json_block(text)
    if block:
        try:
            parsed = json.loads(block)
        except (ValueError, TypeError):
            parsed = None
        if isinstance(parsed, dict) and ("doc_type" in parsed or "fields" in parsed):
            return _facts_from_dict(parsed, text)
    return DocumentFacts.unreadable(raw=text)


def _no_fallback_for(surface: Surface) -> bool:
    """Owner 2026-08-09 (live acceptance) REVERSED lab-one §4.19 (LAB was
    Gemini-only): the lab gets the second eye like everyone else — a file is
    refused only when BOTH eyes failed to recognise it. No surface refuses the
    fallback today; the seam stays for the next surface that must."""
    return False


# Owner 2026-08-09: the primary eye answering one of these about a lab file is
# a SHRUG, not a reading — e.g. an anketa trailer page (a mostly blank sheet
# with a printed declaration + signature) came back «other» and the pack lost
# a page. One second opinion from the other eye; «not recognised» stands only
# when both eyes agree.
_SHRUG_DOC_TYPES: Final[frozenset[str]] = frozenset(
    {"other", "screenshot", "selfie", "document"}
)


class DocumentReaderService:
    """The ONE shared vision service (unchanged external contract). Holds BOTH
    reader adapters — `GeminiVisionReader` and `ClaudeVisionReader` (Sonnet 5) —
    and resolves the read ORDER per file via `route_vision_read` (fix-2b §4.2:
    mime → known label → surface). Resolves the file to read from the
    CODE-supplied `file_id`
    (a deterministic `files`-row lookup), never the model's echoed text.
    Chosen-primary `unreadable` → the other eye → dead-letter; the external
    `read` still returns `DocumentFacts`, never a silent empty success.
    """

    __slots__ = ("_claude", "_escalator", "_files_repo", "_gemini", "_redis")

    def __init__(
        self,
        *,
        gemini: VisionReader,
        claude: VisionReader,
        files_repo: FilesRepository,
        redis: Redis | None = None,
        escalator: VisionEscalator | None = None,
    ) -> None:
        self._gemini = gemini
        self._claude = claude
        self._files_repo = files_repo
        # 1d Task 19: the kill-switch lever + the throttled topic pager.
        # Optional (None = off) so pre-1d direct constructions stay valid;
        # the provider injects both.
        self._redis = redis
        self._escalator = escalator

    async def read(
        self,
        *,
        telegram_id: int,
        prompt: str,
        file_id: str | None,
        surface: Surface,
        response_schema: types.Schema | None = None,
    ) -> DocumentFacts:
        # design §10: NEVER log raw bytes. The started log fires AFTER file
        # resolution so it carries the chosen route; every pre-resolution failure
        # path below emits its own explicit event instead.
        if self._redis is not None and await self._redis.get("vision:kill"):
            # C20: `SET vision:kill 1` = the ops lever — one global flag, the
            # surface named in the (throttled) notice.
            # Route through `_escalate`, NOT `self._escalator.escalate` directly:
            # the wrapper falls back to a WARNING when no escalator is wired
            # (a construction the ctor still blesses). Calling the escalator
            # directly under an `is not None` guard would return this read with
            # ZERO log lines — the `document_read_started` INFO now fires after
            # file resolution, so this branch is the only thing that speaks.
            await self._escalate(
                source=VisionErrorSource.VISION,
                cause=InfraErrorCause.KILLED,
                line=f"vision killed by ops flag (surface={surface})",
            )
            return DocumentFacts.unreadable()
        if file_id is None:
            # The seam MUST supply the code-set file_id; None = an orchestration
            # bug → surface it (error topic), never a silent wrong-file read.
            logger.error("read_file_no_file_id", tid=telegram_id, surface=surface)
            return DocumentFacts.unreadable()
        record = await self._files_repo.by_telegram_file_id(file_id)
        if record is None:
            logger.error(
                "read_file_unknown_file_id",
                tid=telegram_id,
                surface=surface,
                file_id=file_id,
            )
            return DocumentFacts.unreadable()

        ref = FileRef(
            gs_uri=record.gs_uri,
            mime=record.mime or "application/octet-stream",
            local_path=None,
            file_id=file_id,
        )
        route = route_vision_read(
            mime=ref.mime, category=record.category, surface=surface
        )
        primary_reader, fallback_reader = (
            (self._gemini, self._claude)
            if route.primary is LlmProvider.GEMINI
            else (self._claude, self._gemini)
        )
        # After resolution, so the chosen route is on the event; the earlier
        # failure paths each emit their own explicit event.
        logger.info(
            "document_read_started",
            tid=telegram_id,
            surface=surface,
            file_id=file_id,
            route=route.primary.value,
            rule=route.rule.value,
        )
        primary_facts = await primary_reader.read(
            ref=ref,
            prompt=prompt,
            telegram_id=telegram_id,
            contact_id=record.contact_id,
            surface=surface,
            response_schema=response_schema,
        )
        facts = primary_facts
        if facts.doc_type == UNREADABLE and not _no_fallback_for(surface):
            logger.warning(
                "vision_fallback",
                tid=telegram_id,
                surface=surface,
                route=route.primary.value,
            )
            facts = await fallback_reader.read(
                ref=ref,
                prompt=prompt,
                telegram_id=telegram_id,
                contact_id=record.contact_id,
                surface=surface,
                response_schema=response_schema,
            )
            if facts.doc_type != UNREADABLE and primary_facts.infra_error is not None:
                # Taxonomy case 1: the PRIMARY infra-failed but the fallback
                # read it — one throttled degradation page naming actual roles.
                await self._escalate(
                    source=_SOURCE_OF[route.primary],
                    cause=primary_facts.infra_error,
                    line=(
                        f"vision degraded: {route.primary}"
                        f" {primary_facts.infra_error}, running on the"
                        f" {route.fallback} fallback"
                        f" (surface={surface}, contact={record.contact_id},"
                        f" file={file_id})"
                    ),
                )
        elif surface is Surface.LAB_OPERATOR and facts.doc_type in _SHRUG_DOC_TYPES:
            facts = await self._lab_second_opinion(
                facts,
                reader=fallback_reader,
                ref=ref,
                prompt=prompt,
                telegram_id=telegram_id,
                contact_id=record.contact_id,
                response_schema=response_schema,
            )
        if facts.doc_type == UNREADABLE:
            p_cause = primary_facts.infra_error
            f_cause = facts.infra_error
            if p_cause is not None or f_cause is not None:
                await self._page_both_unread(
                    p_cause,
                    f_cause,
                    route=route,
                    surface=surface,
                    contact_id=record.contact_id,
                    file_id=file_id,
                )
                return facts
            # Taxonomy case 4 (owner F4): both unreadable for a BUSINESS
            # reason (blurry photo, non-medical file) → WARNING, no topic.
            logger.warning(
                "document_read_dead_letter",
                tid=telegram_id,
                surface=surface,
                file_id=file_id,
            )
            return facts
        logger.info(
            "document_read_completed",
            tid=telegram_id,
            surface=surface,
            doc_type=facts.doc_type,
            parse_ok=facts.parse_ok,
            field_count=len(facts.fields),
        )
        return facts

    async def _page_both_unread(
        self,
        p_cause: InfraErrorCause | None,
        f_cause: InfraErrorCause | None,
        *,
        route: VisionRoute,
        surface: Surface,
        contact_id: int | None,
        file_id: str,
    ) -> None:
        """Taxonomy cases 2+3, PROVIDER-keyed and position-independent: the
        Claude-side cause wins the claude:{cause} axis when it is "serious →
        immediately" (credit/auth/stream — all of them); else page on the
        Gemini-side cause. Reduces exactly to the old behavior for the
        Gemini-primary order (test-pinned)."""
        if route.primary is LlmProvider.GEMINI:
            gemini_cause, claude_cause = p_cause, f_cause
        else:
            gemini_cause, claude_cause = f_cause, p_cause
        if claude_cause is not None and claude_cause in _CLAUDE_CAUSES:
            source, cause = VisionErrorSource.CLAUDE, claude_cause
        else:
            known = gemini_cause or claude_cause
            assert known is not None  # the caller guards on at least one cause
            source, cause = VisionErrorSource.GEMINI, known
        await self._escalate(
            source=source,
            cause=cause,
            line=(
                f"document not read: Gemini={gemini_cause},"
                f" Claude={claude_cause}"
                f" (surface={surface}, contact={contact_id},"
                f" file={file_id})"
            ),
        )

    async def _lab_second_opinion(
        self,
        shrug: DocumentFacts,
        *,
        reader: VisionReader,
        ref: FileRef,
        prompt: str,
        telegram_id: int,
        contact_id: int | None,
        response_schema: types.Schema | None,
    ) -> DocumentFacts:
        """Owner 2026-08-09: the primary eye read a lab file but did not
        recognise it as a document of the pack («other» — e.g. an anketa
        trailer page). The other eye looks ONCE; its answer replaces the shrug
        only when it actually recognised something — otherwise the shrug
        stands and the matcher escalates as before."""
        logger.info(
            "vision_second_opinion",
            tid=telegram_id,
            surface=Surface.LAB_OPERATOR,
            file_id=ref.file_id,
            primary_doc_type=shrug.doc_type,
        )
        second = await reader.read(
            ref=ref,
            prompt=prompt,
            telegram_id=telegram_id,
            contact_id=contact_id,
            surface=Surface.LAB_OPERATOR,
            response_schema=response_schema,
        )
        if second.doc_type not in _SHRUG_DOC_TYPES and second.doc_type != UNREADABLE:
            return second
        return shrug

    async def _escalate(
        self, *, source: VisionErrorSource, cause: InfraErrorCause, line: str
    ) -> None:
        if self._escalator is None:
            # Escalation not wired (pre-1d construction) — keep the old
            # honest WARNING so the failure is at least visible in logs.
            logger.warning(
                "vision_infra_error_unescalated",
                source=source,
                cause=cause,
                line=line,
            )
            return
        await self._escalator.escalate(source=source, cause=cause, line=line)
