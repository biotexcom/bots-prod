"""f7 §4.13: transcribe_audio — bytes-part on the Vertex client, one llm_usage
row per response, None on error/blocked/empty (the caller degrades honestly)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from google.genai import errors

from libs.models.enums import LlmProvider, LlmPurpose, Surface
from libs.vision.transcribe import (
    VOICE_TRANSCRIPT_PREFIX,
    VOICE_TRANSCRIPT_UNAVAILABLE,
    AudioTranscriber,
    transcribe_audio,
)

pytestmark = [pytest.mark.asyncio]


def _client(text: str | None = "salom", *, raises: bool = False) -> MagicMock:
    client = MagicMock()
    if raises:
        client.aio.models.generate_content = AsyncMock(
            side_effect=errors.APIError(500, {"error": {"message": "boom"}})
        )
    else:
        resp = MagicMock()
        resp.text = text
        resp.usage_metadata = None
        client.aio.models.generate_content = AsyncMock(return_value=resp)
    return client


async def test_transcribe_returns_text_and_records_usage() -> None:
    recorder = AsyncMock()
    out = await transcribe_audio(
        _client("Ассалому алейкум"),
        data=b"OGG",
        mime="audio/ogg",
        model="gemini-3.5-flash",
        recorder=recorder,
        contact_id=77,
        surface=Surface.DOCTOR_OPERATOR,
    )
    assert out == "Ассалому алейкум"
    kw = recorder.record.await_args.kwargs
    assert kw["provider"] is LlmProvider.GEMINI
    assert kw["purpose"] is LlmPurpose.TRANSCRIBE
    assert kw["contact_id"] == 77


async def test_transcribe_api_error_returns_none() -> None:
    recorder = AsyncMock()
    out = await transcribe_audio(
        _client(raises=True),
        data=b"OGG",
        mime="audio/ogg",
        model="m",
        recorder=recorder,
        contact_id=None,
        surface=Surface.DOCTOR_OPERATOR,
    )
    assert out is None
    recorder.record.assert_not_awaited()  # no response — nothing to bill


async def test_transcribe_empty_returns_none() -> None:
    out = await transcribe_audio(
        _client(""),
        data=b"OGG",
        mime="audio/ogg",
        model="m",
        recorder=AsyncMock(),
        contact_id=None,
        surface=Surface.DOCTOR_OPERATOR,
    )
    assert out is None


async def test_bundle_delegates() -> None:
    t = AudioTranscriber(client=_client("ha"), model="m", recorder=AsyncMock())
    assert (
        await t.transcribe(
            data=b"x", mime="audio/ogg", contact_id=1, surface=Surface.DOCTOR_OPERATOR
        )
        == "ha"
    )


def test_interface_tokens_are_pinned_shapes() -> None:
    assert VOICE_TRANSCRIPT_PREFIX == "[voice transcript]"
    assert VOICE_TRANSCRIPT_UNAVAILABLE == "[voice transcript unavailable]"
