import dataclasses
import json
from unittest.mock import AsyncMock

import pytest
import structlog
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.files.model import FileRecord
from libs.llm.engine.document_reader import (
    DocumentFacts,
    DocumentReaderService,
    parse_document_reply,
)
from libs.models.enums import FileCategory, FileSource, Surface

_BASE_RECORD = FileRecord(
    id=1,
    contact_id=None,
    category=FileCategory.UNCLASSIFIED,
    telegram_file_id="F",
    gs_uri="gs://b/k",
    content_hash="h",
    mime="image/jpeg",
    size_bytes=1,
    source=FileSource.LAB,
    created_by=1,
)


def _reader(facts: DocumentFacts) -> AsyncMock:
    r = AsyncMock()
    r.read.return_value = facts
    return r


def _record(**over: object) -> FileRecord:
    return dataclasses.replace(_BASE_RECORD, **over)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "raw",
    [
        '{"doc_type": "analysis_form", '
        '"fields": {"name": "Karimova", "hemoglobin": "120"}}',
        '```json\n{"doc_type": "analysis_form", '
        '"fields": {"name": "Karimova", "hemoglobin": "120"}}\n```',
        "Here is the result:\n```\n"
        '{"doc_type":"analysis_form",'
        '"fields":{"name":"Karimova","hemoglobin":"120"}}\n```',
    ],
)
def test_parse_recovers_fenced_and_prefixed_json(raw: str) -> None:
    facts = parse_document_reply(raw)
    assert facts.parse_ok is True
    assert facts.doc_type == "analysis_form"
    assert facts.fields["hemoglobin"] == "120"


@pytest.mark.parametrize("raw", ["", "not json at all", "{broken", "[]", "null"])
def test_parse_survives_malformed_reply(raw: str) -> None:
    facts = parse_document_reply(raw)
    assert facts.parse_ok is False
    assert facts.doc_type == "unreadable"
    assert facts.fields == {}
    assert facts.raw == raw


def test_second_object_in_tail_recovered() -> None:
    facts = parse_document_reply(
        '{"doc_type": "passport", "fields": {}} Дополнительно: {"note": "x"}'
    )
    assert facts.parse_ok and facts.doc_type == "passport"


def test_stray_closing_brace_recovered() -> None:
    facts = parse_document_reply('{"doc_type": "passport"}}')
    assert facts.parse_ok and facts.doc_type == "passport"


def test_truncated_json_still_unreadable() -> None:
    facts = parse_document_reply('{"doc_type": "passp')
    assert not facts.parse_ok and facts.doc_type == "unreadable"


def test_parse_valid_dict_without_doc_type_defaults_to_unknown() -> None:
    # A well-formed JSON object that simply omits doc_type still parses OK; the
    # type defaults to "unknown" (NOT "unreadable" — the doc WAS read).
    facts = parse_document_reply('{"fields": {"name": "Karimova"}}')
    assert facts.parse_ok is True
    assert facts.doc_type == "unknown"
    assert facts.fields == {"name": "Karimova"}


@pytest.mark.parametrize(
    "raw",
    [
        '{"doc_type": "passport"}',  # fields key absent
        '{"doc_type": "passport", "fields": "oops"}',  # fields not an object
        '{"doc_type": "passport", "fields": [1, 2]}',  # fields a list
    ],
)
def test_parse_valid_dict_with_bad_fields_yields_empty_fields(raw: str) -> None:
    # Missing or wrongly-typed "fields" → parse still succeeds with no fields,
    # never a crash and never a silent "unreadable".
    facts = parse_document_reply(raw)
    assert facts.parse_ok is True
    assert facts.doc_type == "passport"
    assert facts.fields == {}


# ---- parser properties (Post-work /test-quality) ----------------------------


@given(text=st.text(alphabet=st.characters(blacklist_categories=["Cs"]), max_size=400))
@settings(max_examples=200, deadline=None)
def test_parse_never_raises_and_failure_is_always_unreadable(text: str) -> None:
    facts = parse_document_reply(text)
    assert facts.raw == text
    if not facts.parse_ok:
        assert facts.doc_type == "unreadable"
        assert facts.fields == {}


@given(
    doc_type=st.text(
        alphabet=st.characters(blacklist_categories=["Cs"], blacklist_characters="{}"),
        min_size=1,
        max_size=30,
    ),
    prefix=st.text(
        alphabet=st.characters(blacklist_categories=["Cs"], blacklist_characters="{}"),
        max_size=60,
    ),
    suffix=st.text(alphabet=st.characters(blacklist_categories=["Cs"]), max_size=60),
)
@settings(max_examples=200, deadline=None)
def test_parse_extracts_first_object_under_any_wrapping(
    doc_type: str, prefix: str, suffix: str
) -> None:
    # Any prose prefix (no braces) + any tail after the FIRST complete object —
    # raw_decode-first must still recover the object (1c §4.12).
    payload = json.dumps({"doc_type": doc_type, "fields": {}}, ensure_ascii=False)
    facts = parse_document_reply(f"{prefix}{payload}{suffix}")
    assert facts.parse_ok is True
    assert facts.doc_type == doc_type


async def test_read_resolves_fileref_and_uses_primary() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(
        contact_id=7, telegram_file_id="F1", mime="application/pdf", size_bytes=9
    )
    primary = _reader(DocumentFacts(doc_type="analysis_form", parse_ok=True))
    fallback = _reader(DocumentFacts(doc_type="unreadable"))
    svc = DocumentReaderService(primary=primary, fallback=fallback, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F1", surface=Surface.LAB_OPERATOR
    )
    assert facts.doc_type == "analysis_form"
    fallback.read.assert_not_awaited()
    ref = primary.read.call_args.kwargs["ref"]
    assert ref.gs_uri == "gs://b/k"
    assert ref.mime == "application/pdf"
    assert primary.read.call_args.kwargs["contact_id"] == 7


async def test_read_falls_back_when_primary_unreadable() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()
    primary = _reader(DocumentFacts(doc_type="unreadable"))
    fallback = _reader(DocumentFacts(doc_type="passport", parse_ok=True))
    svc = DocumentReaderService(primary=primary, fallback=fallback, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F", surface=Surface.LAB_OPERATOR
    )
    assert facts.doc_type == "passport"
    fallback.read.assert_awaited_once()


async def test_read_dead_letters_when_both_unreadable() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()
    svc = DocumentReaderService(
        primary=_reader(DocumentFacts(doc_type="unreadable")),
        fallback=_reader(DocumentFacts(doc_type="unreadable")),
        files_repo=files,
    )
    with structlog.testing.capture_logs() as logs:
        facts = await svc.read(
            telegram_id=1, prompt="x", file_id="F", surface=Surface.LAB_OPERATOR
        )
    assert facts.doc_type == "unreadable"
    # A genuinely-unreadable document is a WARNING business outcome, NOT an
    # error-topic page (regression guard — it used to page via log_claude_error).
    dead_letter = [log for log in logs if log["event"] == "document_read_dead_letter"]
    assert dead_letter and all(log["log_level"] == "warning" for log in dead_letter)


async def test_read_missing_file_id_is_error_not_silent() -> None:
    svc = DocumentReaderService(
        primary=AsyncMock(), fallback=AsyncMock(), files_repo=AsyncMock()
    )
    with structlog.testing.capture_logs() as logs:
        facts = await svc.read(
            telegram_id=1, prompt="x", file_id=None, surface=Surface.LAB_OPERATOR
        )
    assert facts.doc_type == "unreadable"
    assert any(log["log_level"] == "error" for log in logs)


async def test_read_unknown_file_id_is_error_not_silent() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = None
    svc = DocumentReaderService(
        primary=AsyncMock(), fallback=AsyncMock(), files_repo=files
    )
    with structlog.testing.capture_logs() as logs:
        facts = await svc.read(
            telegram_id=1, prompt="x", file_id="ghost", surface=Surface.LAB_OPERATOR
        )
    assert facts.doc_type == "unreadable"
    assert any(log["log_level"] == "error" for log in logs)


def test_parse_keeps_full_structured_object() -> None:
    raw = (
        '```json\n{"doc_type":"analysis_form","patient":"Rahmonova",'
        '"form_date":"2026-06-20","is_result":true,'
        '"analyses":[{"name":"TSH","value":"2.1","unit":"mIU/L",'
        '"reference":"0.4-4.0","flag":"normal"}]}\n```'
    )
    facts = parse_document_reply(raw)
    assert facts.parse_ok
    assert facts.structured["patient"] == "Rahmonova"
    assert facts.structured["analyses"][0]["flag"] == "normal"


def test_leading_stray_object_is_skipped_for_the_facts_object() -> None:
    # Silent-failure review [4]: a prose-echoed snippet before the real facts
    # must not masquerade as a successful "unknown" read — the scan skips
    # non-facts-shaped objects and still finds the real one.
    facts = parse_document_reply(
        'Например: {"note": "пример"} — вот результат: '
        '{"doc_type": "passport", "fields": {"name": "Karimova"}}'
    )
    assert facts.parse_ok is True
    assert facts.doc_type == "passport"


def test_only_non_facts_object_stays_unreadable_when_wrapped() -> None:
    # No facts-shaped object anywhere + garbage around → LOUD unreadable
    # (fallback eye / dead-letter), never a silent parse_ok="unknown".
    facts = parse_document_reply('prose {"note": "x"} more prose')
    assert facts.parse_ok is False
    assert facts.doc_type == "unreadable"
