"""T34: the room translator — Gemini Flash behind a narrow port.

A lab holds one Uzbek room and one Russian room, and every human line has to
reach both. The port is one method wide on purpose: it is the ONE thing the
mirror needs, and `None` is its whole failure vocabulary — the mirror posts the
original and pages rather than dropping a word.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from google.genai import errors

from libs.models.enums import LlmProvider, LlmPurpose, Surface
from libs.rooms.translator import GeminiTranslator, translate_line

pytestmark = [pytest.mark.asyncio]


def _client(text: str | None = "Здравствуйте", *, raises: bool = False) -> MagicMock:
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


async def test_translate_returns_the_models_text() -> None:
    out = await translate_line(
        _client("Здравствуйте"),
        text="Assalomu alaykum",
        source="uz",
        target="ru",
        model="gemini-3.5-flash",
        recorder=AsyncMock(),
        contact_id=None,
    )
    assert out == "Здравствуйте"


async def test_an_api_error_returns_none_and_warns() -> None:
    """The mirror must never see an exception: a failed translation is a line
    posted in its original words plus a page, not a lost message."""
    import structlog

    recorder = AsyncMock()
    with structlog.testing.capture_logs() as logs:
        out = await translate_line(
            _client(raises=True),
            text="Assalomu alaykum",
            source="uz",
            target="ru",
            model="m",
            recorder=recorder,
            contact_id=None,
        )

    assert out is None
    assert any(e["event"] == "room_translate_failed" for e in logs)
    recorder.record.assert_not_awaited()


async def test_uz_output_passes_the_latin_guard() -> None:
    """The Uzbek room is Latin-script. A model that answers in Cyrillic is
    latinized on the way out — the same seam every other UZ surface uses."""
    out = await translate_line(
        _client("Ассалому алейкум"),
        text="Здравствуйте",
        source="ru",
        target="uz",
        model="m",
        recorder=AsyncMock(),
        contact_id=None,
    )
    assert out is not None
    assert "Ассалому" not in out


async def test_usage_is_recorded_with_purpose_translate() -> None:
    recorder = AsyncMock()
    await translate_line(
        _client("Здравствуйте"),
        text="Assalomu alaykum",
        source="uz",
        target="ru",
        model="m",
        recorder=recorder,
        contact_id=77,
    )
    kw = recorder.record.await_args.kwargs
    assert kw["provider"] is LlmProvider.GEMINI
    assert kw["purpose"] is LlmPurpose.TRANSLATE
    assert kw["surface"] is Surface.LAB_OPERATOR
    assert kw["contact_id"] == 77


async def test_empty_text_short_circuits_without_a_call() -> None:
    """A caption-less file costs nothing — and an empty prompt would just
    invite the model to invent one."""
    client = _client()
    recorder = AsyncMock()

    out = await translate_line(
        client,
        text="   ",
        source="uz",
        target="ru",
        model="m",
        recorder=recorder,
        contact_id=None,
    )

    assert out == "   "
    client.aio.models.generate_content.assert_not_awaited()
    recorder.record.assert_not_awaited()


async def test_same_language_needs_no_model() -> None:
    """The mirror asks per room; a room whose language already matches the
    origin's is a no-op, not a round trip."""
    client = _client()

    out = await translate_line(
        client,
        text="Assalomu alaykum",
        source="uz",
        target="uz",
        model="m",
        recorder=AsyncMock(),
        contact_id=None,
    )

    assert out == "Assalomu alaykum"
    client.aio.models.generate_content.assert_not_awaited()


async def test_an_empty_answer_is_a_failure_not_an_empty_line() -> None:
    out = await translate_line(
        _client(""),
        text="Assalomu alaykum",
        source="uz",
        target="ru",
        model="m",
        recorder=AsyncMock(),
        contact_id=None,
    )
    assert out is None


async def test_the_bundle_delegates_with_its_own_client_and_model() -> None:
    client = _client("Здравствуйте")
    translator = GeminiTranslator(
        client=client, model="gemini-3.5-flash", recorder=AsyncMock()
    )

    out = await translator.translate("Assalomu alaykum", source="uz", target="ru")

    assert out == "Здравствуйте"
    assert client.aio.models.generate_content.await_args.kwargs["model"] == (
        "gemini-3.5-flash"
    )
