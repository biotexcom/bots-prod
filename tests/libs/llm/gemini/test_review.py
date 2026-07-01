from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.llm.gemini import review as review_mod
from libs.llm.gemini.config import GeminiConfig
from libs.llm.gemini.review import (
    build_contents,
    build_generate_config,
    gemini_review,
)
from libs.llm.gemini.schema import (
    GeminiReviewError,
    ReviewInput,
    ReviewResult,
)

_MODEL = "gemini-3.1-pro-preview"
_INP = ReviewInput(document="D", diff="F", rules="R", self_review="S")


def _result() -> ReviewResult:
    return ReviewResult(
        findings=[],
        strengths=["clear"],
        disagreements_with_author=[],
        verdict="approved",
    )


def _resp(parsed: object, cached: int = 0) -> SimpleNamespace:
    return SimpleNamespace(
        parsed=parsed,
        usage_metadata=SimpleNamespace(
            prompt_token_count=100,
            candidates_token_count=20,
            thoughts_token_count=10,
            cached_content_token_count=cached,
        ),
    )


def _client(side_effect: object) -> MagicMock:
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(side_effect=side_effect)
    return client


def test_build_contents_labels_all_four_inputs() -> None:
    body = build_contents(_INP)
    for label in ("ARTIFACT", "DIFF", "RULES", "SELF_REVIEW"):
        assert label in body
    assert "D" in body and "F" in body and "R" in body and "S" in body


def test_generate_config_rejects_both_brain_and_cache() -> None:
    with pytest.raises(ValueError, match="both"):
        build_generate_config(
            GeminiConfig(),
            response_schema=ReviewResult,
            brain="b",
            cached_content="c",
        )


def test_generate_config_rejects_neither() -> None:
    with pytest.raises(ValueError, match=r"neither|either"):
        build_generate_config(
            GeminiConfig(),
            response_schema=ReviewResult,
            brain=None,
            cached_content=None,
        )


async def test_happy_path_returns_result_and_writes_ledger(
    tmp_path: Path,
) -> None:
    ledger = tmp_path / "costs.csv"
    client = _client([_resp(_result())])
    out = await gemini_review(
        _INP,
        client=client,
        config=GeminiConfig(),
        model=_MODEL,
        ledger_path=ledger,
        phase="ph",
        stage="§6",
        brain="BRAIN",
    )
    assert out.verdict == "approved"
    assert ledger.exists()
    assert "gemini-3.1-pro-preview" in ledger.read_text()
    assert client.aio.models.generate_content.await_count == 1


async def test_happy_path_emits_started_and_completed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = MagicMock()
    monkeypatch.setattr(review_mod, "logger", log)
    client = _client([_resp(_result())])
    await gemini_review(
        _INP,
        client=client,
        config=GeminiConfig(),
        model=_MODEL,
        ledger_path=tmp_path / "c.csv",
        phase="ph",
        stage="§6",
        brain="BRAIN",
    )
    events = [c.args[0] for c in log.info.call_args_list]
    assert "gemini_review_started" in events
    assert "gemini_review_completed" in events


async def test_none_parsed_retries_then_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # stamina is disabled in tests (autouse) → one attempt, then the schema
    # error surfaces as GeminiReviewError; no ledger row (no billable result).
    logged: list[str] = []
    monkeypatch.setattr(
        review_mod,
        "log_claude_error",
        lambda classified, event, **kw: logged.append(event),
    )
    client = _client([_resp(None)])
    with pytest.raises(GeminiReviewError):
        await gemini_review(
            _INP,
            client=client,
            config=GeminiConfig(),
            model=_MODEL,
            ledger_path=tmp_path / "c.csv",
            phase="ph",
            stage="§6",
            brain="BRAIN",
        )
    assert "gemini_review_failed" in logged
    assert not (tmp_path / "c.csv").exists()


async def test_api_error_is_classified_logged_and_reraised(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from google.genai import errors

    logged: list[str] = []
    monkeypatch.setattr(
        review_mod,
        "log_claude_error",
        lambda classified, event, **kw: logged.append(event),
    )
    # Verified SDK signature: APIError(code, response_json, response=None);
    # _get_status/_get_code read response_json["error"]. ClientError ⊂ APIError.
    boom = errors.ClientError(
        429,
        {
            "error": {
                "code": 429,
                "status": "RESOURCE_EXHAUSTED",
                "message": "rate limit",
            }
        },
    )
    client = _client(boom)
    with pytest.raises(GeminiReviewError):
        await gemini_review(
            _INP,
            client=client,
            config=GeminiConfig(),
            model=_MODEL,
            ledger_path=tmp_path / "c.csv",
            phase="ph",
            stage="§6",
            brain="BRAIN",
        )
    assert logged == ["gemini_review_failed"]
