"""The ONE shared vision adapter (ports & adapters, design §4 / reuse §1.4/§3).

Every surface (manager passport/receipts, lab forms, doctor documents) reads
documents through this one service → one document-reader brain, never a
per-surface copy. Each file is read in a FRESH isolated session (`remember=False`)
on the DOCUMENT_READER surface (lab pool, vision on): cheap (each image read
once) and accurate (no cross-file value mix-ups).

Opus JSON is NOT guaranteed (design §3.6) → defensive parse: strip ```json
fences, find the JSON object, `json.loads`; on ANY failure return a structured
`unreadable` fact — never crash, never a silent empty success.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import structlog

from libs.vision.reader import FileRef

if TYPE_CHECKING:
    from libs.files.repo import FilesRepository
    from libs.vision.reader import VisionReader

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class DocumentFacts:
    doc_type: str
    fields: dict[str, str] = field(default_factory=dict)
    structured: dict[str, Any] = field(default_factory=dict)  # full parsed object
    parse_ok: bool = False
    raw: str = ""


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


def parse_document_reply(text: str) -> DocumentFacts:
    block = _extract_json_block(text)
    if block:
        try:
            data = json.loads(block)
        except (ValueError, TypeError):
            data = None
        if isinstance(data, dict):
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
                raw=text,
            )
    return DocumentFacts(doc_type="unreadable", fields={}, parse_ok=False, raw=text)


class DocumentReaderService:
    """The ONE shared vision service (unchanged external contract). Delegates to
    a `VisionReader` port — `GeminiVisionReader` (primary, reads gs:// natively)
    with a `ClaudeVisionReader` fallback (1a design §4.1). Resolves the file to
    read from `ctx.file_id` (a deterministic `files`-row lookup, D1), never the
    model's echoed text. Primary `unreadable` → fallback → dead-letter; the
    external `read` still returns `DocumentFacts`, never a silent empty success.
    """

    __slots__ = ("_fallback", "_files_repo", "_primary")

    def __init__(
        self,
        *,
        primary: VisionReader,
        fallback: VisionReader,
        files_repo: FilesRepository,
    ) -> None:
        self._primary = primary
        self._fallback = fallback
        self._files_repo = files_repo

    async def read(
        self, *, telegram_id: int, prompt: str, file_id: str | None, surface: str
    ) -> DocumentFacts:
        # design §10: NEVER log raw bytes; log a facts summary + parse flag.
        logger.info("document_read_started", tid=telegram_id, surface=surface)
        if file_id is None:
            # The seam MUST supply the code-set file_id; None = an orchestration
            # bug → surface it (error topic), never a silent wrong-file read.
            logger.error("read_file_no_file_id", tid=telegram_id, surface=surface)
            return DocumentFacts(doc_type="unreadable", parse_ok=False)
        record = await self._files_repo.by_telegram_file_id(file_id)
        if record is None:
            logger.error(
                "read_file_unknown_file_id",
                tid=telegram_id,
                surface=surface,
                file_id=file_id,
            )
            return DocumentFacts(doc_type="unreadable", parse_ok=False)

        ref = FileRef(
            gs_uri=record.gs_uri,
            mime=record.mime or "application/octet-stream",
            size=record.size_bytes or 0,
            local_path=None,
            file_id=file_id,
        )
        facts = await self._primary.read(
            ref=ref,
            prompt=prompt,
            telegram_id=telegram_id,
            contact_id=record.contact_id,
            surface=surface,
        )
        if facts.doc_type == "unreadable":
            logger.warning("vision_fallback", tid=telegram_id, surface=surface)
            facts = await self._fallback.read(
                ref=ref,
                prompt=prompt,
                telegram_id=telegram_id,
                contact_id=record.contact_id,
                surface=surface,
            )
        if facts.doc_type == "unreadable":
            # Both eyes returned unreadable. This is a BUSINESS outcome (a blurry
            # photo, a non-medical file, a legitimately unparseable document) — NOT
            # a pageable infra error, so it is a WARNING, never an error-topic page
            # (the OLD behaviour: an unreadable doc was a warning). The underlying
            # INFRA failures (Gemini APIError, a Claude stream error / credit) are
            # already surfaced at their source in the adapters.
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
