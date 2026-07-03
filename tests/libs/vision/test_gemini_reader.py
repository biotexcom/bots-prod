"""GeminiVisionReader — parse + usage record + fallback signals (mocked client)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from libs.vision.gemini_reader import GeminiVisionReader
from libs.vision.reader import FileRef


class _Usage:
    prompt_token_count = 100
    candidates_token_count = 20
    thoughts_token_count = 0
    cached_content_token_count = 0


def _resp(text: str, finish: str = "STOP") -> MagicMock:
    cand = MagicMock()
    cand.finish_reason = finish
    r = MagicMock()
    r.text = text
    r.candidates = [cand]
    r.prompt_feedback = None
    r.usage_metadata = _Usage()
    return r


async def test_gemini_read_parses_and_records_usage() -> None:
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_resp('{"doc_type":"analysis_form","fields":{"hb":"120"}}')
    )
    recorder = AsyncMock()
    reader = GeminiVisionReader(
        client=client, model="gemini-3.1-pro-preview", recorder=recorder
    )
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="application/pdf", size=1),
        prompt="read",
        telegram_id=1,
        contact_id=7,
        surface="lab_operator",
    )
    assert facts.parse_ok
    assert facts.doc_type == "analysis_form"
    recorder.record.assert_awaited_once()
    _, kw = recorder.record.call_args
    assert kw["provider"] == "gemini"
    assert kw["contact_id"] == 7
    assert kw["tokens_in"] == 100
    assert kw["tokens_out"] == 20
    assert kw["surface"] == "lab_operator"


async def test_gemini_safety_finish_returns_unreadable_signal() -> None:
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_resp("", finish="SAFETY")
    )
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="image/jpeg", size=1),
        prompt="x",
        telegram_id=1,
        contact_id=None,
        surface="lab_operator",
    )
    assert facts.doc_type == "unreadable"
    assert facts.parse_ok is False


async def test_gemini_empty_candidates_returns_unreadable() -> None:
    client = MagicMock()
    empty = MagicMock()
    empty.text = ""
    empty.candidates = []
    empty.prompt_feedback = None
    empty.usage_metadata = _Usage()
    client.aio.models.generate_content = AsyncMock(return_value=empty)
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="image/jpeg", size=1),
        prompt="x",
        telegram_id=1,
        contact_id=None,
        surface="lab_operator",
    )
    assert facts.doc_type == "unreadable"


async def test_gemini_api_error_returns_unreadable_signal() -> None:
    from google.genai import errors

    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        side_effect=errors.APIError(429, {"message": "rl"})
    )
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="image/jpeg", size=1),
        prompt="x",
        telegram_id=1,
        contact_id=None,
        surface="lab_operator",
    )
    assert facts.doc_type == "unreadable"
