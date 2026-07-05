"""The ONE shared vision service — the caller of the `VisionReader` port (ports &
adapters, design §4 / reuse §1.4/§3; 1a refactor to Gemini-primary).

Every surface (manager passport/receipts, lab forms, doctor documents) reads
documents through this one service → one entry point, never a per-surface copy.
It resolves the `FileRef` from `ctx.file_id`, then delegates the read to the port:
`GeminiVisionReader` (primary, a flat Vertex call on `gs://` — no Claude session)
with a `ClaudeVisionReader` fallback (the Opus document-reader manager, the ONLY
path that runs a `remember=False` session and the video montage). This service
runs no session itself.

Neither provider guarantees clean JSON → defensive parse: strip ```json fences,
find the JSON object, `json.loads`; on ANY failure return a structured
`unreadable` fact — never crash, never a silent empty success.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Final

import structlog

from libs.vision.reader import FileRef

if TYPE_CHECKING:
    from redis.asyncio import Redis

    from libs.files.repo import FilesRepository
    from libs.models.enums import Surface
    from libs.vision.escalation import VisionEscalator
    from libs.vision.reader import VisionReader

logger = structlog.get_logger(__name__)

# `doc_type` is open (model-supplied) EXCEPT this one control-flow sentinel —
# a failed read. Named so the fallback/dead-letter/paging branches below cannot
# diverge on a typo (a mistyped literal would route a failed read as a success).
UNREADABLE: Final = "unreadable"


class InfraErrorCause(StrEnum):
    """WHY a vision read infra-failed (1d §D-4.14). None on the facts =
    a genuine BUSINESS unreadable (blurry photo) — never pages (owner F4)."""

    GEMINI_API = "gemini_api"
    GEMINI_BLOCKED = "gemini_blocked"
    CLAUDE_STREAM = "claude_stream"
    CREDIT = "credit"
    AUTH = "auth"


# The "serious → immediately" categories (foundation §11-12).
_CLAUDE_CAUSES = frozenset(
    {InfraErrorCause.CLAUDE_STREAM, InfraErrorCause.CREDIT, InfraErrorCause.AUTH}
)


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


class DocumentReaderService:
    """The ONE shared vision service (unchanged external contract). Delegates to
    a `VisionReader` port — `GeminiVisionReader` (primary, reads gs:// natively)
    with a `ClaudeVisionReader` fallback (1a design §4.1). Resolves the file to
    read from `ctx.file_id` (a deterministic `files`-row lookup, D1), never the
    model's echoed text. Primary `unreadable` → fallback → dead-letter; the
    external `read` still returns `DocumentFacts`, never a silent empty success.
    """

    __slots__ = ("_escalator", "_fallback", "_files_repo", "_primary", "_redis")

    def __init__(
        self,
        *,
        primary: VisionReader,
        fallback: VisionReader,
        files_repo: FilesRepository,
        redis: Redis | None = None,
        escalator: VisionEscalator | None = None,
    ) -> None:
        self._primary = primary
        self._fallback = fallback
        self._files_repo = files_repo
        # 1d Task 19: the kill-switch lever + the throttled topic pager.
        # Optional (None = off) so pre-1d direct constructions stay valid;
        # the provider injects both.
        self._redis = redis
        self._escalator = escalator

    async def read(
        self, *, telegram_id: int, prompt: str, file_id: str | None, surface: Surface
    ) -> DocumentFacts:
        # design §10: NEVER log raw bytes; log a facts summary + parse flag.
        logger.info("document_read_started", tid=telegram_id, surface=surface)
        if self._redis is not None and await self._redis.get("vision:kill"):
            # C20: `SET vision:kill 1` = the ops lever — one global flag, the
            # surface named in the (throttled) notice.
            if self._escalator is not None:
                await self._escalator.escalate(
                    source="vision",
                    cause="killed",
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
        primary_facts = await self._primary.read(
            ref=ref,
            prompt=prompt,
            telegram_id=telegram_id,
            contact_id=record.contact_id,
            surface=surface,
        )
        facts = primary_facts
        if facts.doc_type == UNREADABLE:
            logger.warning("vision_fallback", tid=telegram_id, surface=surface)
            facts = await self._fallback.read(
                ref=ref,
                prompt=prompt,
                telegram_id=telegram_id,
                contact_id=record.contact_id,
                surface=surface,
            )
            if facts.doc_type != UNREADABLE and primary_facts.infra_error is not None:
                # Taxonomy case 1 (§D-4.14): Gemini down but the Claude
                # fallback DID read it — a throttled degradation page.
                await self._escalate(
                    source="gemini",
                    cause=primary_facts.infra_error.value,
                    line=(
                        f"vision degraded: Gemini {primary_facts.infra_error},"
                        " running on the Claude fallback"
                        f" (surface={surface}, contact={record.contact_id},"
                        f" file={file_id})"
                    ),
                )
        if facts.doc_type == UNREADABLE:
            p_cause = primary_facts.infra_error
            f_cause = facts.infra_error
            if p_cause is not None or f_cause is not None:
                # Taxonomy cases 2+3: an infra failure somewhere — ONE combined
                # ERROR per window (the double-page risk is test-pinned). The
                # key prefers the claude:{cause} axis when the FALLBACK broke
                # (credit/auth are the "serious → immediately" categories).
                if f_cause is not None and f_cause in _CLAUDE_CAUSES:
                    source, cause = "claude", f_cause.value
                else:
                    known = p_cause or f_cause
                    assert known is not None  # guarded above
                    source, cause = "gemini", known.value
                await self._escalate(
                    source=source,
                    cause=cause,
                    line=(
                        f"document not read: Gemini={p_cause}, Claude={f_cause}"
                        f" (surface={surface}, contact={record.contact_id},"
                        f" file={file_id})"
                    ),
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

    async def _escalate(self, *, source: str, cause: str, line: str) -> None:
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
