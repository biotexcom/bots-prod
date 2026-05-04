"""ClaudeSonnet46LLMNormalizer — success / refusal / SDK-error / cancellation /
concurrency-cap / cache-control / shape adapter coverage (Phase S12)."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import anthropic
import pydantic
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from potential.models.llm import NormalizedResult
from potential.services.llm_normalizer import (
    ClaudeSonnet46LLMNormalizer,
    GeminiLLMNormalizer,
)
from potential.services.protocols import LLMNormalizer

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_response(
    *,
    short_ru: str = "x",
    short_uz: str = "x",
    full_ru: str = "xx",
    full_uz: str = "xx",
    stop_reason: str | None = "end_turn",
    cache_read_tokens: int = 0,
    cache_creation_tokens: int = 0,
) -> MagicMock:
    resp = MagicMock()
    resp.stop_reason = stop_reason
    resp.parsed_output = NormalizedResult(
        short_ru=short_ru,
        short_uz=short_uz,
        full_ru=full_ru,
        full_uz=full_uz,
        original_lang="ru",
        normalized_by_llm=True,
        llm_failed=False,
    )
    resp.usage = MagicMock(
        cache_read_input_tokens=cache_read_tokens,
        cache_creation_input_tokens=cache_creation_tokens,
        output_tokens=20,
    )
    return resp


def _make_normalizer(
    parse_mock: AsyncMock | None = None,
    *,
    max_concurrency: int = 5,
) -> ClaudeSonnet46LLMNormalizer:
    n = ClaudeSonnet46LLMNormalizer(
        api_key="sk-ant-fake", max_concurrency=max_concurrency
    )
    if parse_mock is not None:
        n._client.messages.parse = parse_mock  # type: ignore[method-assign]
    return n


# ---------------------------------------------------------------------------
# Protocol conformance
# ---------------------------------------------------------------------------


def test_concrete_satisfies_protocol() -> None:
    n = ClaudeSonnet46LLMNormalizer(api_key="sk-ant-fake")
    assert isinstance(n, LLMNormalizer)


def test_gemini_alias_points_to_claude() -> None:
    """Backward-compat alias kept for one cycle (S13 cleanup)."""
    assert GeminiLLMNormalizer is ClaudeSonnet46LLMNormalizer


def test_protocol_method_surface_matches_concrete() -> None:
    """If new methods land on the Protocol the concrete class MUST grow too."""
    public_proto = {m for m in dir(LLMNormalizer) if not m.startswith("_")}
    public_concrete = {
        m for m in dir(ClaudeSonnet46LLMNormalizer) if not m.startswith("_")
    }
    assert public_proto <= public_concrete, (
        f"Missing methods on concrete class: {public_proto - public_concrete}"
    )


def test_constructor_rejects_empty_api_key() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        ClaudeSonnet46LLMNormalizer(api_key="")


# ---------------------------------------------------------------------------
# Success path — 4-field happy case
# ---------------------------------------------------------------------------


class TestSuccessPath:
    async def test_returns_4_fields_post_clamp(self) -> None:
        parse = AsyncMock(
            return_value=_make_response(
                short_ru="плохо",
                short_uz="yomon",
                full_ru="чувствует себя плохо",
                full_uz="o'zini yomon his qilmoqda",
            )
        )
        n = _make_normalizer(parse)

        result = await n.normalize_bilingual("input", source_lang="ru")

        assert result.short_ru == "плохо"
        assert result.short_uz == "yomon"
        assert result.full_ru == "чувствует себя плохо"
        assert result.full_uz == "o'zini yomon his qilmoqda"
        assert result.original_lang == "ru"
        assert result.normalized_by_llm is True
        assert result.llm_failed is False

    async def test_source_lang_uz_preserved(self) -> None:
        parse = AsyncMock(return_value=_make_response())
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("kasal", source_lang="uz")
        assert result.original_lang == "uz"

    async def test_short_invariant_25_chars(self) -> None:
        # S14 §1.5 — short cap is 25 chars enforced by `Field(max_length=25)`
        # on `NormalizedResult.short_*`. The Anthropic SDK's `messages.parse`
        # validates against this Field; an over-cap LLM emit raises
        # `pydantic.ValidationError` inside the SDK, which we catch and route
        # to `_failure_fallback` (covered by `test_validation_error_falls_back`).
        # Here we assert the success-path invariant: any returned short is ≤25.
        parse = AsyncMock(
            return_value=_make_response(
                short_ru="x" * 25,
                short_uz="y" * 25,
                full_ru="полное описание",
                full_uz="to'liq tavsif",
            )
        )
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("x", source_lang="ru")
        assert len(result.short_ru) <= 25
        assert len(result.short_uz) <= 25

    async def test_full_clamped_to_500(self) -> None:
        parse = AsyncMock(
            return_value=_make_response(
                short_ru="x",
                short_uz="x",
                full_ru="a" * 600,
                full_uz="b" * 600,
            )
        )
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("x", source_lang="ru")
        assert len(result.full_ru) <= 500
        assert len(result.full_uz) <= 500

    async def test_full_uz_falls_back_to_full_ru_when_empty(self) -> None:
        parse = AsyncMock(
            return_value=_make_response(
                short_ru="x",
                short_uz="x",
                full_ru="полное описание",
                full_uz="",
            )
        )
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("x", source_lang="ru")
        assert result.full_uz == "полное описание"


# ---------------------------------------------------------------------------
# System prompt cache-control + user message body shape
# ---------------------------------------------------------------------------


class TestSystemPromptShape:
    async def test_system_prompt_marked_for_caching(self) -> None:
        parse = AsyncMock(return_value=_make_response())
        n = _make_normalizer(parse)
        await n.normalize_bilingual("input", source_lang="ru")

        kwargs = parse.call_args.kwargs
        assert "system" in kwargs
        sys_blocks = kwargs["system"]
        assert isinstance(sys_blocks, list)
        assert sys_blocks[0]["type"] == "text"
        assert sys_blocks[0]["cache_control"] == {"type": "ephemeral"}

    async def test_user_message_carries_event_context(self) -> None:
        parse = AsyncMock(return_value=_make_response())
        n = _make_normalizer(parse)
        await n.normalize_bilingual(
            "input", source_lang="ru", event_context="cancellation reason"
        )
        msgs = parse.call_args.kwargs["messages"]
        assert msgs[0]["role"] == "user"
        # event_context must NOT be in the system prompt (cache integrity)
        assert "cancellation reason" in msgs[0]["content"]
        sys_text = parse.call_args.kwargs["system"][0]["text"]
        assert "cancellation reason" not in sys_text

    async def test_uses_sonnet_46_model(self) -> None:
        parse = AsyncMock(return_value=_make_response())
        n = _make_normalizer(parse)
        await n.normalize_bilingual("x", source_lang="ru")
        assert parse.call_args.kwargs["model"] == "claude-sonnet-4-6"

    async def test_uses_output_format_normalized_result(self) -> None:
        parse = AsyncMock(return_value=_make_response())
        n = _make_normalizer(parse)
        await n.normalize_bilingual("x", source_lang="ru")
        assert parse.call_args.kwargs["output_format"] is NormalizedResult


# ---------------------------------------------------------------------------
# Graceful degradation — every retryable SDK exception
# ---------------------------------------------------------------------------


def _make_sdk_error(cls: type[BaseException]) -> BaseException:
    """Build an SDK exception instance regardless of its required args."""
    if cls is anthropic.RateLimitError:
        return anthropic.RateLimitError(
            "rate", response=MagicMock(status_code=429), body=None
        )
    if cls is anthropic.InternalServerError:
        return anthropic.InternalServerError(
            "internal", response=MagicMock(status_code=500), body=None
        )
    if cls is anthropic.APIStatusError:
        return anthropic.APIStatusError(
            "status", response=MagicMock(status_code=500), body=None
        )
    if cls is anthropic.AuthenticationError:
        return anthropic.AuthenticationError(
            "auth", response=MagicMock(status_code=401), body=None
        )
    if cls is anthropic.PermissionDeniedError:
        return anthropic.PermissionDeniedError(
            "perm", response=MagicMock(status_code=403), body=None
        )
    if cls is anthropic.NotFoundError:
        return anthropic.NotFoundError(
            "notfound", response=MagicMock(status_code=404), body=None
        )
    if cls is anthropic.BadRequestError:
        return anthropic.BadRequestError(
            "bad", response=MagicMock(status_code=400), body=None
        )
    if cls is anthropic.APIConnectionError:
        return anthropic.APIConnectionError(request=MagicMock())
    if cls is anthropic.APITimeoutError:
        return anthropic.APITimeoutError(request=MagicMock())
    if cls is pydantic.ValidationError:
        # ValidationError has private __init__; build via from_exception_data
        return pydantic.ValidationError.from_exception_data(
            "NormalizedResult", line_errors=[]
        )
    if cls is TimeoutError:
        return TimeoutError("timeout")
    msg = f"Unhandled SDK exception class: {cls!r}"
    raise AssertionError(msg)


class TestGracefulDegradation:
    @pytest.mark.parametrize(
        "exc_cls",
        [
            anthropic.RateLimitError,
            anthropic.APIConnectionError,
            anthropic.APITimeoutError,
            anthropic.AuthenticationError,
            anthropic.BadRequestError,
            pydantic.ValidationError,
            TimeoutError,
        ],
    )
    async def test_sdk_error_returns_failure_fallback(
        self, exc_cls: type[BaseException]
    ) -> None:
        parse = AsyncMock(side_effect=_make_sdk_error(exc_cls))
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("original text", source_lang="ru")
        assert result.llm_failed is True
        assert result.normalized_by_llm is False
        assert result.short_ru == result.short_uz == "original text"[:20].rstrip()
        assert result.full_ru == result.full_uz == "original text"[:500].rstrip()

    @pytest.mark.parametrize(
        ("exc_cls", "expected_category"),
        [
            (anthropic.APIConnectionError, "transient"),
            (anthropic.APITimeoutError, "transient"),
            (anthropic.RateLimitError, "transient"),
            (anthropic.InternalServerError, "transient"),
            (TimeoutError, "transient"),
            (anthropic.AuthenticationError, "system"),
            (anthropic.PermissionDeniedError, "system"),
            (anthropic.NotFoundError, "system"),
            (anthropic.BadRequestError, "content"),
            (pydantic.ValidationError, "content"),
        ],
    )
    async def test_normalizer_classifies_exception_by_category(
        self,
        exc_cls: type[BaseException],
        expected_category: str,
    ) -> None:
        """S13 sub-scope D — every caught SDK exception sets error_category."""
        parse = AsyncMock(side_effect=_make_sdk_error(exc_cls))
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("original text", source_lang="ru")
        assert result.llm_failed is True
        assert result.error_category == expected_category

    async def test_refusal_returns_failure_fallback(self) -> None:
        parse = AsyncMock(
            return_value=_make_response(stop_reason="refusal"),
        )
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("dangerous prompt", source_lang="ru")
        assert result.llm_failed is True
        assert result.normalized_by_llm is False
        # PM-S13-7: refusal is a content/prompt issue → trainee re-phrases.
        assert result.error_category == "content"

    async def test_invalid_parsed_output_shape_returns_failure_fallback(self) -> None:
        bad = MagicMock()
        bad.stop_reason = "end_turn"
        bad.parsed_output = "not a NormalizedResult"  # silly shape
        bad.usage = MagicMock()
        parse = AsyncMock(return_value=bad)
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("input", source_lang="ru")
        assert result.llm_failed is True
        # Defensive bucket: SDK shape mismatch → transient (likely SDK version drift).
        assert result.error_category == "transient"

    async def test_successful_call_has_none_error_category(self) -> None:
        """S13 sub-scope D — happy path leaves error_category=None."""
        parse = AsyncMock(return_value=_make_response())
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("hello", source_lang="ru")
        assert result.llm_failed is False
        assert result.error_category is None


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    async def test_empty_text_short_circuits(self) -> None:
        parse = AsyncMock()
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("", source_lang="ru")
        assert result.short_ru == result.short_uz == ""
        assert result.full_ru == result.full_uz == ""
        assert result.normalized_by_llm is False
        assert result.llm_failed is False
        parse.assert_not_awaited()

    async def test_whitespace_only_short_circuits(self) -> None:
        parse = AsyncMock()
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("   \n\t", source_lang="uz")
        assert result.normalized_by_llm is False
        parse.assert_not_awaited()


# ---------------------------------------------------------------------------
# Cancellation propagation
# ---------------------------------------------------------------------------


class TestCancellationPropagates:
    async def test_cancelled_error_not_swallowed(self) -> None:
        parse = AsyncMock(side_effect=asyncio.CancelledError())
        n = _make_normalizer(parse)
        with pytest.raises(asyncio.CancelledError):
            await n.normalize_bilingual("x", source_lang="ru")


# ---------------------------------------------------------------------------
# Concurrency cap (Hypothesis-style instrumentation)
# ---------------------------------------------------------------------------


class TestBoundedConcurrency:
    async def test_semaphore_caps_in_flight_calls_at_max(self) -> None:
        """20 concurrent calls → max in-flight count never exceeds 5."""
        n = _make_normalizer(max_concurrency=5)
        gate = asyncio.Event()
        active = 0
        peak = 0

        async def fake_parse(**_kw: object) -> MagicMock:
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await gate.wait()
            active -= 1
            return _make_response()

        n._client.messages.parse = AsyncMock(side_effect=fake_parse)  # type: ignore[method-assign]

        async with asyncio.TaskGroup() as tg:
            for _ in range(20):
                tg.create_task(n.normalize_bilingual("x", source_lang="ru"))
            for _ in range(5):
                await asyncio.sleep(0)
            gate.set()
        assert peak <= 5


# ---------------------------------------------------------------------------
# Property-based — source_lang preserved + degraded equalizes ru/uz
# ---------------------------------------------------------------------------


@settings(
    max_examples=20,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(source_lang=st.sampled_from(["ru", "uz"]))
async def test_property_source_lang_preserved(source_lang: str) -> None:
    parse = AsyncMock(return_value=_make_response())
    n = _make_normalizer(parse)
    result = await n.normalize_bilingual("x", source_lang=source_lang)  # type: ignore[arg-type]
    assert result.original_lang == source_lang


@settings(
    max_examples=20,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    source_lang=st.sampled_from(["ru", "uz"]),
    text=st.text(min_size=1, max_size=200),
)
async def test_property_llm_failed_always_equalizes_ru_uz(
    source_lang: str,
    text: str,
) -> None:
    """For any input, degraded NormalizedResult has short_ru == short_uz."""
    parse = AsyncMock(side_effect=_make_sdk_error(anthropic.APIConnectionError))
    n = _make_normalizer(parse)
    result = await n.normalize_bilingual(text, source_lang=source_lang)  # type: ignore[arg-type]
    if result.llm_failed:
        assert result.short_ru == result.short_uz
        assert result.full_ru == result.full_uz
        assert result.normalized_by_llm is False


# ---------------------------------------------------------------------------
# Logging observability
# ---------------------------------------------------------------------------


class TestLogging:
    async def test_success_logs_call_succeeded_with_cache_metrics(self) -> None:
        parse = AsyncMock(
            return_value=_make_response(
                cache_read_tokens=1000, cache_creation_tokens=2200
            )
        )
        n = _make_normalizer(parse)
        with patch("potential.services.llm_normalizer.logger") as mock_logger:
            await n.normalize_bilingual("x", source_lang="ru")
        mock_logger.info.assert_called_once()
        call = mock_logger.info.call_args
        assert call.args[0] == "llm_call_succeeded"
        assert call.kwargs["source_lang"] == "ru"
        assert call.kwargs["text_length"] == 1
        assert call.kwargs["cache_read_tokens"] == 1000
        assert call.kwargs["cache_creation_tokens"] == 2200
        assert "latency_ms" in call.kwargs

    async def test_transient_failure_logs_at_warning(self) -> None:
        """S13 sub-scope D — APIConnectionError → `llm_call_transient_error` WARNING."""
        parse = AsyncMock(side_effect=_make_sdk_error(anthropic.APIConnectionError))
        n = _make_normalizer(parse)
        with patch("potential.services.llm_normalizer.logger") as mock_logger:
            await n.normalize_bilingual("x", source_lang="ru")
        mock_logger.warning.assert_called_once()
        call = mock_logger.warning.call_args
        assert call.args[0] == "llm_call_transient_error"
        assert call.kwargs["error"] == "APIConnectionError"
        assert call.kwargs["source_lang"] == "ru"
        assert call.kwargs["exc_info"] is True

    async def test_system_failure_logs_at_error(self) -> None:
        """S13 sub-scope D — AuthenticationError → `llm_call_system_error` ERROR."""
        parse = AsyncMock(side_effect=_make_sdk_error(anthropic.AuthenticationError))
        n = _make_normalizer(parse)
        with patch("potential.services.llm_normalizer.logger") as mock_logger:
            await n.normalize_bilingual("x", source_lang="ru")
        mock_logger.error.assert_called_once()
        call = mock_logger.error.call_args
        assert call.args[0] == "llm_call_system_error"
        assert call.kwargs["error"] == "AuthenticationError"

    async def test_content_failure_logs_at_info(self) -> None:
        """S13 sub-scope D: ValidationError → `llm_call_content_error` INFO log."""
        parse = AsyncMock(side_effect=_make_sdk_error(pydantic.ValidationError))
        n = _make_normalizer(parse)
        with patch("potential.services.llm_normalizer.logger") as mock_logger:
            await n.normalize_bilingual("x", source_lang="ru")
        mock_logger.info.assert_called_once()
        call = mock_logger.info.call_args
        assert call.args[0] == "llm_call_content_error"
        assert call.kwargs["error"] == "ValidationError"

    async def test_refusal_logs_at_info_classified_as_content(self) -> None:
        """S13 sub-scope D, PM-S13-7 — refusal classified as `content`, INFO log.

        Replaces the S12 ERROR-level escalation: a safety refusal is a
        content/prompt issue, not infra; trainee re-phrases.
        """
        parse = AsyncMock(return_value=_make_response(stop_reason="refusal"))
        n = _make_normalizer(parse)
        with patch("potential.services.llm_normalizer.logger") as mock_logger:
            await n.normalize_bilingual("x", source_lang="ru")
        mock_logger.info.assert_called_once()
        call = mock_logger.info.call_args
        assert call.args[0] == "llm_call_safety_refusal"
        assert call.kwargs["log_event_prefix"] == "llm_call"


# ---------------------------------------------------------------------------
# normalize_short — Phase S11 contract still works post-S12 migration
# ---------------------------------------------------------------------------


class TestNormalizeShort:
    async def test_returns_invariant_25_chars(self) -> None:
        # S14 §1.5 — short cap is 25 chars enforced by Pydantic `Field`.
        # Same invariant story as TestSuccessPath.test_short_invariant_25_chars:
        # over-cap emits raise ValidationError inside the SDK and route to
        # `_failure_fallback`; this asserts the success-path invariant.
        parse = AsyncMock(
            return_value=_make_response(
                short_ru="массаж по понедельникам",  # 23 chars — within cap
                short_uz="dushanba massaj qilish",  # 22 chars — within cap
                full_ru="ходит на массаж",
                full_uz="massajga qatnaydi",
            )
        )
        n = _make_normalizer(parse)
        result = await n.normalize_short("ходит на массаж", source_lang="ru")
        assert len(result.short_ru) <= 25
        assert len(result.short_uz) <= 25
        assert not result.short_ru.endswith(" ")
        assert not result.short_uz.endswith(" ")
        assert result.normalized_by_llm is True
        assert result.original_lang == "ru"

    async def test_failure_falls_back_to_clamped_original(self) -> None:
        # S14 §1.5 — fallback clamp is now 25 chars (was 20).
        parse = AsyncMock(side_effect=_make_sdk_error(anthropic.APIConnectionError))
        n = _make_normalizer(parse)
        long_input = "очень длинная фраза описывающая ситуацию пациента"
        result = await n.normalize_short(long_input, source_lang="ru")
        assert result.llm_failed is True
        assert result.short_ru == long_input[:25].rstrip()
        assert result.short_uz == long_input[:25].rstrip()
        assert len(result.short_ru) <= 25

    async def test_empty_short_circuits(self) -> None:
        parse = AsyncMock()
        n = _make_normalizer(parse)
        result = await n.normalize_short("   ", source_lang="ru")
        assert result.short_ru == result.short_uz == ""
        assert result.llm_failed is False
        assert result.normalized_by_llm is False
        parse.assert_not_awaited()


# ---------------------------------------------------------------------------
# SDK shape adapter (PM-S12-12)
# ---------------------------------------------------------------------------


class TestSdkShape:
    async def test_response_parsed_output_attribute_used(self) -> None:
        """We read `response.parsed_output` (NEW SDK shape ≥ 0.40.0)."""
        parse = AsyncMock(return_value=_make_response(short_ru="ok", short_uz="ok"))
        n = _make_normalizer(parse)
        result = await n.normalize_bilingual("x", source_lang="ru")
        assert result.short_ru == "ok"
        assert result.short_uz == "ok"

    def test_anthropic_version_pinned_in_pyproject(self) -> None:
        from pathlib import Path

        toml = Path(__file__).resolve().parents[3] / "pyproject.toml"
        text = toml.read_text(encoding="utf-8")
        assert "anthropic>=0.40.0" in text
