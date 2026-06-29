from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import pytest

from libs.llm.engine.claude_process_manager import ClaudeProcessManager, StreamEvent
from libs.llm.engine.document_reader import (
    DocumentFacts,
    DocumentReaderService,
    parse_document_reply,
)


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


async def test_read_keeps_answer_when_error_event_trails_a_valid_end() -> None:
    # A stream that yields a valid result then an error event must still parse
    # the answer we already got — `errored` alone must not discard a good reply.
    mgr = AsyncMock(spec=ClaudeProcessManager)

    async def _gen(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="end", text='{"doc_type": "passport", "fields": {}}')
        yield StreamEvent(kind="error", text="late timeout")

    mgr.send.side_effect = _gen
    svc = DocumentReaderService(mgr)
    facts = await svc.read(telegram_id=111, prompt="x")
    assert facts.parse_ok is True
    assert facts.doc_type == "passport"


async def test_read_streams_then_parses() -> None:
    mgr = AsyncMock(spec=ClaudeProcessManager)

    async def _gen(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(
            kind="end", text='{"doc_type": "passport", "fields": {"dob": "1998-05-25"}}'
        )

    mgr.send.side_effect = _gen
    svc = DocumentReaderService(mgr)
    facts = await svc.read(telegram_id=111, prompt="read this passport")

    assert facts == DocumentFacts(
        doc_type="passport",
        fields={"dob": "1998-05-25"},
        structured={"doc_type": "passport", "fields": {"dob": "1998-05-25"}},
        parse_ok=True,
        raw='{"doc_type": "passport", "fields": {"dob": "1998-05-25"}}',
    )
    # memory-less one-shot: remember=False, no tool_context
    _, kwargs = mgr.send.call_args
    assert kwargs["remember"] is False


async def test_read_on_stream_error_returns_unreadable() -> None:
    mgr = AsyncMock(spec=ClaudeProcessManager)

    async def _gen(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="error", text="timeout")

    mgr.send.side_effect = _gen
    svc = DocumentReaderService(mgr)
    facts = await svc.read(telegram_id=111, prompt="x")
    assert facts.parse_ok is False
    assert facts.doc_type == "unreadable"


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
