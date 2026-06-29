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

from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error

if TYPE_CHECKING:
    from libs.llm.engine.claude_process_manager import ClaudeProcessManager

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
    __slots__ = ("_mgr",)

    def __init__(self, reader_manager: ClaudeProcessManager) -> None:
        self._mgr = reader_manager

    async def read(self, *, telegram_id: int, prompt: str) -> DocumentFacts:
        # design §10: NEVER log raw bytes; log a facts summary + parse flag.
        logger.info("document_read_started", tid=telegram_id)
        answer = ""
        error_text = ""
        async for ev in self._mgr.send(telegram_id, prompt, remember=False):
            if ev.kind == "end":
                answer = ev.text
            elif ev.kind == "error":
                error_text = ev.text
        if error_text and not answer:
            # A stream error with no answer is an INFRA failure (Claude down,
            # idle timeout, or the $200/mo Agent-SDK credit exhausted) — NOT a
            # genuinely-unreadable document. Route it through the shared choke
            # point so it reaches the error topic + is classified (credit_limit
            # etc.); never swallow it as a silent "unreadable". (error-handling
            # §3, CLAUDE.md Claude budget.) The caller surface still sees
            # `unreadable` until LAB2 gives it a service-error banner.
            log_claude_error(
                ClaudeBannerTemplates.classify_error(error_text),
                "document_read_failed",
                tid=telegram_id,
                error=error_text,
            )
            return DocumentFacts(doc_type="unreadable", parse_ok=False, raw=error_text)
        facts = parse_document_reply(answer)
        if not facts.parse_ok:
            logger.warning(
                "document_read_parse_failed", tid=telegram_id, raw_len=len(answer)
            )
        logger.info(
            "document_read_completed",
            tid=telegram_id,
            doc_type=facts.doc_type,
            parse_ok=facts.parse_ok,
            field_count=len(facts.fields),
        )
        return facts
