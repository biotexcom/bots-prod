from unittest.mock import AsyncMock

import pytest

from libs.services.claude_process_manager import ClaudeProcessManager, StreamEvent
from libs.services.document_reader import (
    DocumentFacts,
    DocumentReaderService,
    parse_document_reply,
)


@pytest.mark.parametrize(
    "raw",
    [
        '{"doc_type": "analysis_form", "fields": {"name": "Karimova", "hemoglobin": "120"}}',
        '```json\n{"doc_type": "analysis_form", "fields": {"name": "Karimova", "hemoglobin": "120"}}\n```',
        'Here is the result:\n```\n{"doc_type":"analysis_form","fields":{"name":"Karimova","hemoglobin":"120"}}\n```',
    ],
)
def test_parse_recovers_fenced_and_prefixed_json(raw):
    facts = parse_document_reply(raw)
    assert facts.parse_ok is True
    assert facts.doc_type == "analysis_form"
    assert facts.fields["hemoglobin"] == "120"


@pytest.mark.parametrize("raw", ["", "not json at all", "{broken", "[]", "null"])
def test_parse_survives_malformed_reply(raw):
    facts = parse_document_reply(raw)
    assert facts.parse_ok is False
    assert facts.doc_type == "unreadable"
    assert facts.fields == {}
    assert facts.raw == raw


async def test_read_streams_then_parses():
    mgr = AsyncMock(spec=ClaudeProcessManager)

    async def _gen(*_a, **_k):
        yield StreamEvent(
            kind="end", text='{"doc_type": "passport", "fields": {"dob": "1998-05-25"}}'
        )

    mgr.send.side_effect = _gen
    svc = DocumentReaderService(mgr)
    facts = await svc.read(telegram_id=111, prompt="read this passport")

    assert facts == DocumentFacts(
        doc_type="passport",
        fields={"dob": "1998-05-25"},
        parse_ok=True,
        raw='{"doc_type": "passport", "fields": {"dob": "1998-05-25"}}',
    )
    # memory-less one-shot: remember=False, no tool_context
    _, kwargs = mgr.send.call_args
    assert kwargs["remember"] is False


async def test_read_on_stream_error_returns_unreadable():
    mgr = AsyncMock(spec=ClaudeProcessManager)

    async def _gen(*_a, **_k):
        yield StreamEvent(kind="error", text="timeout")

    mgr.send.side_effect = _gen
    svc = DocumentReaderService(mgr)
    facts = await svc.read(telegram_id=111, prompt="x")
    assert facts.parse_ok is False
    assert facts.doc_type == "unreadable"
