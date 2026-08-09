"""GeminiVisionReader — parse + usage record + fallback signals (mocked client)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from libs.models.enums import LlmProvider, LlmPurpose, Surface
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
        ref=FileRef(gs_uri="gs://b/k", mime="application/pdf"),
        prompt="read",
        telegram_id=1,
        contact_id=7,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.parse_ok
    assert facts.doc_type == "analysis_form"
    recorder.record.assert_awaited_once()
    _, kw = recorder.record.call_args
    assert kw["provider"] is LlmProvider.GEMINI
    assert kw["purpose"] is LlmPurpose.VISION
    assert kw["contact_id"] == 7
    assert kw["tokens_in"] == 100
    assert kw["tokens_out"] == 20
    assert kw["surface"] is Surface.LAB_OPERATOR


async def test_gemini_safety_settings_are_off_not_block_none() -> None:
    # LOCKED design (foundation §7 / dependency-injection.md §15): safety = OFF ×4,
    # explicitly NOT BLOCK_NONE (OFF disables the filter; BLOCK_NONE still scores and
    # can block medical imagery). Regression guard — the whole vision path depends on
    # medical content never being filtered.
    from google.genai import types

    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_resp('{"doc_type":"analysis_form","fields":{}}')
    )
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="application/pdf"),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    config = client.aio.models.generate_content.call_args.kwargs["config"]
    settings = config.safety_settings
    assert len(settings) == 4
    assert all(s.threshold == types.HarmBlockThreshold.OFF for s in settings)
    assert all(s.threshold != types.HarmBlockThreshold.BLOCK_NONE for s in settings)


async def test_extraction_runs_at_temperature_zero() -> None:
    # vision-speed §4.2: the eye TRANSCRIBES. A sampled temperature only invents
    # variants of a value that is printed on the page.
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_resp('{"doc_type":"passport","fields":{}}')
    )
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    await reader.read(
        ref=FileRef(gs_uri="gs://b/o", mime="image/jpeg"),
        prompt="p",
        telegram_id=1,
        contact_id=None,
        surface=Surface.MANAGER_ANALYSES,
    )
    config = client.aio.models.generate_content.call_args.kwargs["config"]
    assert config.temperature == 0


async def test_gemini_no_gs_uri_returns_unreadable_without_calling_model() -> None:
    # Production-reachable: a GCS-upload failure leaves the row with gs_uri=NULL, so
    # DocumentReaderService builds a FileRef with gs_uri=None. Gemini reads ONLY gs://
    # → this adapter must bail to `unreadable` (the Claude fallback takes the local
    # path) and NEVER call the model.
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock()
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri=None, mime="application/pdf"),
        prompt="x",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.doc_type == "unreadable"
    assert facts.parse_ok is False
    client.aio.models.generate_content.assert_not_awaited()


async def test_gemini_safety_finish_returns_unreadable_signal() -> None:
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_resp("", finish="SAFETY")
    )
    recorder = AsyncMock()
    reader = GeminiVisionReader(client=client, model="m", recorder=recorder)
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="image/jpeg"),
        prompt="x",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.doc_type == "unreadable"
    assert facts.parse_ok is False
    # A SAFETY-blocked 200 still burns tokens → usage MUST be recorded (the row is
    # written BEFORE the _is_blocked bail). Locks the "response → row" cost contract.
    recorder.record.assert_awaited_once()
    assert recorder.record.call_args.kwargs["provider"] == "gemini"


async def test_gemini_prompt_feedback_block_is_unreadable() -> None:
    # A prompt-level block: the candidate finished STOP with non-empty text, but
    # prompt_feedback.block_reason is set — a distinct block shape from finish_reason.
    client = MagicMock()
    resp = _resp('{"doc_type":"analysis_form","fields":{}}', finish="STOP")
    resp.prompt_feedback = MagicMock(block_reason="SAFETY")
    client.aio.models.generate_content = AsyncMock(return_value=resp)
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="image/jpeg"),
        prompt="x",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.doc_type == "unreadable"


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
        ref=FileRef(gs_uri="gs://b/k", mime="image/jpeg"),
        prompt="x",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.doc_type == "unreadable"


async def test_gemini_api_error_returns_unreadable_signal() -> None:
    from google.genai import errors

    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        side_effect=errors.APIError(429, {"message": "rl"})
    )
    recorder = AsyncMock()
    reader = GeminiVisionReader(client=client, model="m", recorder=recorder)
    facts = await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="image/jpeg"),
        prompt="x",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.doc_type == "unreadable"
    # No response → no usage_metadata → NO llm_usage row (the "no-response → no-row"
    # half of the cost contract; a $0 row here would be a false billing record).
    recorder.record.assert_not_awaited()


# ---- 1d Task 19: infra-error causes ------------------------------------------

from types import SimpleNamespace  # noqa: E402


def _ref(gs_uri: str | None = "gs://b/k.jpg") -> FileRef:
    return FileRef(
        gs_uri=gs_uri,
        mime="image/jpeg",
        local_path=None,
        file_id="F",
    )


async def test_api_error_carries_gemini_api_cause() -> None:
    from google.genai import errors as genai_errors

    from libs.vision.errors import InfraErrorCause

    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        side_effect=genai_errors.APIError(500, {"error": {"message": "boom"}})
    )
    reader = GeminiVisionReader(
        client=client, model="gemini-3.1-pro-preview", recorder=AsyncMock()
    )
    facts = await reader.read(
        ref=_ref(),
        prompt="p",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.infra_error is InfraErrorCause.GEMINI_API


async def test_blocked_carries_gemini_blocked_cause() -> None:
    from libs.vision.errors import InfraErrorCause

    client = MagicMock()
    blocked = SimpleNamespace(
        text="",
        candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name="SAFETY"))],
        prompt_feedback=SimpleNamespace(block_reason="SAFETY"),
        usage_metadata=None,
    )
    client.aio.models.generate_content = AsyncMock(return_value=blocked)
    reader = GeminiVisionReader(
        client=client, model="gemini-3.1-pro-preview", recorder=AsyncMock()
    )
    facts = await reader.read(
        ref=_ref(),
        prompt="p",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.infra_error is InfraErrorCause.GEMINI_BLOCKED


async def test_missing_gs_uri_is_not_infra() -> None:
    # A NULL gs_uri is the fallback-signal path (re-upload heals it) — never
    # an infra page.
    reader = GeminiVisionReader(client=MagicMock(), model="m", recorder=AsyncMock())
    facts = await reader.read(
        ref=_ref(gs_uri=None),
        prompt="p",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert facts.infra_error is None


# ---- owner 2026-08-09: the lab's own, wider read crane --------------------


def test_the_lab_surface_reads_through_its_own_wider_semaphore() -> None:
    from libs.models.enums import Surface
    from libs.vision.gemini_reader import (
        LAB_GEMINI_VISION_SEMAPHORE,
        vision_semaphore_for,
    )

    assert vision_semaphore_for(Surface.LAB_OPERATOR) is LAB_GEMINI_VISION_SEMAPHORE
    assert LAB_GEMINI_VISION_SEMAPHORE._value == 30  # the cap itself (owner 2026-08-10)


def test_every_other_surface_shares_the_flat_two_wide_crane() -> None:
    from libs.models.enums import Surface
    from libs.vision.gemini_reader import GEMINI_VISION_SEMAPHORE, vision_semaphore_for

    for surface in Surface:
        if surface is Surface.LAB_OPERATOR:
            continue
        assert vision_semaphore_for(surface) is GEMINI_VISION_SEMAPHORE
    assert vision_semaphore_for(None) is GEMINI_VISION_SEMAPHORE


async def test_video_economy_is_off_after_the_failed_live_ab() -> None:
    # Owner 2026-08-10: economy (LOW + 0.5 fps) returned an ultrasound with NO
    # organs and a looped 63k-token retry the SAME night it shipped — OFF until
    # an offline A/B proves it. A video read is byte-for-byte the full read.
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_resp('{"doc_type":"ultrasound_video","fields":{}}')
    )
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    await reader.read(
        ref=FileRef(gs_uri="gs://b/v", mime="video/mp4"),
        prompt="p",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    kwargs = client.aio.models.generate_content.call_args.kwargs
    assert kwargs["config"].media_resolution is None
    assert getattr(kwargs["contents"][0], "video_metadata", None) is None


async def test_video_economy_knobs_stay_wired_behind_the_flag() -> None:
    # The knobs survive for the offline A/B day: flag on → LOW + 0.5 fps.
    from unittest.mock import patch as _patch

    from google.genai import types

    import libs.vision.gemini_reader as gr

    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_resp('{"doc_type":"ultrasound_video","fields":{}}')
    )
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    with _patch.object(gr, "_VIDEO_ECONOMY", True):
        await reader.read(
            ref=FileRef(gs_uri="gs://b/v", mime="video/mp4"),
            prompt="p",
            telegram_id=1,
            contact_id=None,
            surface=Surface.LAB_OPERATOR,
        )
    kwargs = client.aio.models.generate_content.call_args.kwargs
    assert (
        kwargs["config"].media_resolution is types.MediaResolution.MEDIA_RESOLUTION_LOW
    )
    assert kwargs["contents"][0].video_metadata.fps == 0.5


async def test_every_read_carries_the_output_cap() -> None:
    # A degenerate looping answer burned 63k tokens ($0.77) for one read — the
    # cap kills a runaway fast. 20k, NOT 8192: the long blanks (ОАК, cytology,
    # anketa pages) transcribe past 8k and were truncated into «could not
    # read» live.
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_resp('{"doc_type":"analysis_form","fields":{}}')
    )
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    await reader.read(
        ref=FileRef(gs_uri="gs://b/k", mime="application/pdf"),
        prompt="p",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    config = client.aio.models.generate_content.call_args.kwargs["config"]
    assert config.max_output_tokens == 20_000


def test_lab_crane_is_thirty_wide() -> None:
    # Owner 2026-08-10: one wave per pack — pack wall-time = one slowest read.
    from libs.vision.gemini_reader import LAB_GEMINI_VISION_SEMAPHORE
    from libs.vision.prefetch import LAB_PREFETCH_CONCURRENCY

    assert LAB_GEMINI_VISION_SEMAPHORE._value == 30
    assert LAB_PREFETCH_CONCURRENCY == 30


async def test_document_reads_keep_full_resolution() -> None:
    # Small print must stay verbatim-readable — the economy mode is VIDEO-only.
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_resp('{"doc_type":"analysis_form","fields":{}}')
    )
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    await reader.read(
        ref=FileRef(gs_uri="gs://b/d", mime="application/pdf"),
        prompt="p",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    kwargs = client.aio.models.generate_content.call_args.kwargs
    assert kwargs["config"].media_resolution is None
    assert getattr(kwargs["contents"][0], "video_metadata", None) is None
