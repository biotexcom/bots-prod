"""LLMNormalizer.normalize_bilingual -- success, retry, degradation, edge cases."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from google.genai import errors as genai_errors
from hypothesis import given, settings
from hypothesis import strategies as st

from potential.models.llm import NormalizedPair
from potential.services.llm_normalizer import GeminiLLMNormalizer
from potential.services.protocols import LLMNormalizer


def _make_response(ru: str, uz: str) -> MagicMock:
    resp = MagicMock()
    resp.text = f'{{"ru": "{ru}", "uz": "{uz}"}}'
    resp.parsed = NormalizedPair(ru=ru, uz=uz)
    return resp


def _make_normalizer(client: MagicMock) -> GeminiLLMNormalizer:
    n = GeminiLLMNormalizer(api_key="fake", model_name="gemini-2.5-flash-lite")
    n._client = client  # type: ignore[assignment]
    return n


def test_concrete_satisfies_protocol() -> None:
    n = GeminiLLMNormalizer(api_key="fake")
    assert isinstance(n, LLMNormalizer)


def test_protocol_method_surface_matches_concrete() -> None:
    """PM-S3-6: grow concrete class whenever Protocol grows, or swap fails."""
    public_proto = {m for m in dir(LLMNormalizer) if not m.startswith("_")}
    public_concrete = {m for m in dir(GeminiLLMNormalizer) if not m.startswith("_")}
    # Protocol defines a public surface that concrete MUST implement. If
    # new methods appear on the Protocol without appearing on the concrete
    # class, runtime_checkable isinstance silently breaks for TestProviders.
    assert public_proto <= public_concrete, (
        f"LLMNormalizer Protocol has methods missing on GeminiLLMNormalizer: "
        f"{public_proto - public_concrete}"
    )


class TestSuccessPath:
    async def test_source_ru_returns_both_versions(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            return_value=_make_response("плохо", "yomon"),
        )
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("плохо", source_lang="ru")

        assert result.reason_ru == "плохо"
        assert result.reason_uz == "yomon"
        assert result.original_lang == "ru"
        assert result.normalized_by_llm is True
        assert result.llm_failed is False

    async def test_source_uz(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            return_value=_make_response("плохо", "yomon"),
        )
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("yomon", source_lang="uz")

        assert result.original_lang == "uz"
        assert result.normalized_by_llm is True


class TestGracefulDegradation:
    @pytest.fixture(autouse=True)
    def _enable_retries(self) -> Iterator[None]:
        # Root conftest flattens stamina retries -- flip off here so we can
        # verify the 3-attempt stamina loop actually runs.
        import stamina

        stamina.set_testing(testing=False)
        yield
        stamina.set_testing(testing=True, attempts=1)

    async def test_retry_exhausted_falls_back_to_original(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            side_effect=httpx.ConnectError("boom"),
        )
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("original text", source_lang="ru")

        assert result.reason_ru == "original text"
        assert result.reason_uz == "original text"
        assert result.normalized_by_llm is False
        assert result.llm_failed is True
        assert client.aio.models.generate_content.await_count == 3

    async def test_timeout_degrades(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(side_effect=TimeoutError())
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("abc", source_lang="uz")
        assert result.llm_failed is True
        assert result.reason_ru == result.reason_uz == "abc"

    async def test_genai_api_error_degrades(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            side_effect=genai_errors.APIError(
                code=500,
                response_json={"error": {"message": "x", "status": "x"}},
            ),
        )
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("abc", source_lang="ru")
        assert result.llm_failed is True


class TestEdgeCases:
    async def test_empty_text_short_circuits_without_llm_call(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock()
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("", source_lang="ru")

        assert result.reason_ru == ""
        assert result.reason_uz == ""
        assert result.normalized_by_llm is False
        assert result.llm_failed is False
        client.aio.models.generate_content.assert_not_awaited()

    async def test_whitespace_only_short_circuits(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock()
        n = _make_normalizer(client)
        result = await n.normalize_bilingual("   \n\t", source_lang="uz")
        assert result.normalized_by_llm is False
        client.aio.models.generate_content.assert_not_awaited()


class TestCancellationPropagates:
    async def test_cancelled_error_not_swallowed(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            side_effect=asyncio.CancelledError(),
        )
        n = _make_normalizer(client)

        with pytest.raises(asyncio.CancelledError):
            await n.normalize_bilingual("abc", source_lang="ru")


class TestBoundedConcurrency:
    async def test_semaphore_caps_in_flight_calls(self) -> None:
        """Prove only max_concurrency calls run concurrently."""
        n = GeminiLLMNormalizer(api_key="fake", max_concurrency=3)
        gate = asyncio.Event()
        active = 0
        peak = 0

        async def fake_generate(**_kw: object) -> MagicMock:
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await gate.wait()
            active -= 1
            return _make_response("ru", "uz")

        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(side_effect=fake_generate)
        n._client = client  # type: ignore[assignment]

        async with asyncio.TaskGroup() as tg:
            for _ in range(10):
                tg.create_task(n.normalize_bilingual("x", source_lang="ru"))
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            gate.set()
        assert peak <= 3


@settings(max_examples=20, deadline=None)
@given(source_lang=st.sampled_from(["ru", "uz"]))
async def test_property_source_lang_preserved(source_lang: str) -> None:
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_make_response("a", "b"),
    )
    n = _make_normalizer(client)
    result = await n.normalize_bilingual("x", source_lang=source_lang)  # type: ignore[arg-type]
    assert result.original_lang == source_lang


@settings(max_examples=20, deadline=None)
@given(
    source_lang=st.sampled_from(["ru", "uz"]),
    text=st.text(min_size=1, max_size=200),
)
async def test_property_llm_failed_always_equalizes_ru_uz(
    source_lang: str,
    text: str,
) -> None:
    """For any input, degraded NormalizedResult has reason_ru == reason_uz."""
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        side_effect=httpx.ConnectError("boom"),
    )
    n = _make_normalizer(client)
    result = await n.normalize_bilingual(text, source_lang=source_lang)  # type: ignore[arg-type]
    if result.llm_failed:
        assert result.reason_ru == result.reason_uz
        assert result.normalized_by_llm is False


async def test_logs_llm_call_succeeded_with_latency() -> None:
    """Verify observability log fires on success path."""
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_make_response("a", "b"),
    )
    n = _make_normalizer(client)
    with patch("potential.services.llm_normalizer.logger") as mock_logger:
        await n.normalize_bilingual("x", source_lang="ru")

    mock_logger.info.assert_called_once()
    call = mock_logger.info.call_args
    assert call.args[0] == "llm_call_succeeded"
    assert call.kwargs["original_lang"] == "ru"
    assert call.kwargs["text_length"] == 1
    assert "latency_ms" in call.kwargs
    assert isinstance(call.kwargs["latency_ms"], int)


async def test_logs_llm_failed_with_exception_info() -> None:
    """Verify degraded path uses logger.exception (includes traceback)."""
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        side_effect=httpx.ConnectError("boom"),
    )
    n = _make_normalizer(client)
    with patch("potential.services.llm_normalizer.logger") as mock_logger:
        await n.normalize_bilingual("x", source_lang="ru")

    mock_logger.exception.assert_called_once()
    call = mock_logger.exception.call_args
    assert call.args[0] == "llm_failed"
    assert call.kwargs["error"] == "ConnectError"
    assert call.kwargs["source_lang"] == "ru"


# ============ Phase S11: normalize_short ==================================


class TestNormalizeShortSuccessPath:
    async def test_returns_clamped_to_20_chars(self) -> None:
        long_ru = "массаж по понедельникам"  # >20 chars
        long_uz = "dushanba kunlari massaj qilish"  # >20 chars
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            return_value=_make_response(long_ru, long_uz),
        )
        n = _make_normalizer(client)

        result = await n.normalize_short("ходит на массаж", source_lang="ru")

        # PM-S11-2: hard 20-char clamp + rstrip applied.
        assert len(result.reason_ru) <= 20
        assert len(result.reason_uz) <= 20
        assert not result.reason_ru.endswith(" ")
        assert not result.reason_uz.endswith(" ")
        assert result.normalized_by_llm is True
        assert result.llm_failed is False
        assert result.original_lang == "ru"

    async def test_short_response_passes_through_unchanged(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            return_value=_make_response("массаж", "massaj"),
        )
        n = _make_normalizer(client)

        result = await n.normalize_short("ходит на массаж", source_lang="ru")

        assert result.reason_ru == "массаж"
        assert result.reason_uz == "massaj"
        assert result.normalized_by_llm is True

    async def test_trailing_space_at_clamp_boundary_stripped(self) -> None:
        """`abcdefghijklmnopqrs ` → [:20] keeps trailing space → rstrip removes."""
        ru = "a" * 19 + " "  # 20 chars total, trailing space
        uz = "b" * 19 + " "
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            return_value=_make_response(ru, uz),
        )
        n = _make_normalizer(client)

        result = await n.normalize_short("x", source_lang="ru")
        assert result.reason_ru == "a" * 19
        assert result.reason_uz == "b" * 19


class TestNormalizeShortDegradation:
    async def test_api_error_returns_clamped_original(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            side_effect=httpx.ConnectError("network down"),
        )
        n = _make_normalizer(client)
        long_input = "очень длинная фраза описывающая ситуацию пациента"  # >20 chars

        result = await n.normalize_short(long_input, source_lang="ru")

        assert result.llm_failed is True
        assert result.normalized_by_llm is False
        # Fallback: original[:20].rstrip() applied to BOTH languages.
        assert result.reason_ru == long_input[:20].rstrip()
        assert result.reason_uz == long_input[:20].rstrip()
        assert len(result.reason_ru) <= 20

    async def test_empty_input_returns_empty_no_llm_call(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            return_value=_make_response("x", "x"),
        )
        n = _make_normalizer(client)

        result = await n.normalize_short("   ", source_lang="ru")

        assert result.reason_ru == ""
        assert result.reason_uz == ""
        assert result.llm_failed is False
        assert result.normalized_by_llm is False
        client.aio.models.generate_content.assert_not_awaited()
