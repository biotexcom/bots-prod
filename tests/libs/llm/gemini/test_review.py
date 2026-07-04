from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from libs.llm.gemini import review as review_mod
from libs.llm.gemini.config import GeminiConfig
from libs.llm.gemini.review import (
    build_contents,
    build_generate_config,
    gemini_review,
)
from libs.llm.gemini.schema import (
    Finding,
    GeminiReviewError,
    ReviewInput,
    ReviewResult,
    Severity,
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


def _finding(severity: Severity) -> Finding:
    return Finding(
        severity=severity,
        perspective="Consistency",
        location="§1",
        claim="c",
        evidence_quote="q",
        proposed_fix="f",
        confidence="high",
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


def test_generate_config_cached_content_path_drops_system_instruction() -> None:
    # The Vertex prompt-cache path: cached_content set, brain (inline
    # system_instruction) None.
    cfg = build_generate_config(
        GeminiConfig(),
        response_schema=ReviewResult,
        brain=None,
        cached_content="cache-id",
    )
    assert cfg.cached_content == "cache-id"
    assert cfg.system_instruction is None


def test_generate_config_safety_off_toggles_settings() -> None:
    on = build_generate_config(
        GeminiConfig(), response_schema=ReviewResult, brain="b", cached_content=None
    )
    assert on.safety_settings is not None
    assert len(on.safety_settings) == 4
    off = build_generate_config(
        replace(GeminiConfig(), safety_off=False),
        response_schema=ReviewResult,
        brain="b",
        cached_content=None,
    )
    assert off.safety_settings is None


async def test_bad_parse_then_valid_recovers_on_retry(
    tmp_path: Path, _real_stamina: None
) -> None:
    # The core resilience feature: a 200 whose JSON did not validate is
    # re-called, and the second (valid) response succeeds. Needs REAL stamina
    # (retries are globally disabled by an autouse fixture).
    ledger = tmp_path / "costs.csv"
    client = _client([_resp(None), _resp(_result())])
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
    assert client.aio.models.generate_content.await_count == 2
    # Both billed responses are recorded: the unparseable retry AND the success.
    statuses = [r.split(",")[-1] for r in ledger.read_text().splitlines()[1:]]
    assert statuses == ["unparseable", "ok"]


async def test_truncated_max_tokens_fails_without_retry(
    tmp_path: Path, _real_stamina: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    # finish_reason=MAX_TOKENS means the JSON was cut by the output budget —
    # an identical retry would bill the same truncation (2026-07-04 incident:
    # 3 billed attempts at 16384, byte-identical). Must fail on the FIRST
    # attempt, be classified + logged, and still record the billed row.
    from google.genai import types

    logged: list[str] = []
    monkeypatch.setattr(
        review_mod,
        "log_claude_error",
        lambda classified, event, **kw: logged.append(event),
    )
    ledger = tmp_path / "costs.csv"
    resp = _resp(None)
    resp.candidates = [
        SimpleNamespace(finish_reason=types.FinishReason.MAX_TOKENS)
    ]
    client = _client([resp, _resp(_result())])  # a 2nd good resp must NOT be reached
    with pytest.raises(GeminiReviewError):
        await gemini_review(
            _INP,
            client=client,
            config=GeminiConfig(),
            model=_MODEL,
            ledger_path=ledger,
            phase="ph",
            stage="§6",
            brain="BRAIN",
        )
    assert client.aio.models.generate_content.await_count == 1  # no retry
    assert logged == ["gemini_review_failed"]
    statuses = [r.split(",")[-1] for r in ledger.read_text().splitlines()[1:]]
    assert statuses == ["unparseable"]  # the billed truncation is recorded


async def test_retry_shifts_seed_and_pins_json_output(
    tmp_path: Path, _real_stamina: None
) -> None:
    # With a fixed seed + temp 0.1 an identical retry is deterministic — the
    # retry must send a DIFFERENT request: seed+1 and a bare-JSON instruction.
    client = _client([_resp(None), _resp(_result())])
    cfg = GeminiConfig()
    await gemini_review(
        _INP,
        client=client,
        config=cfg,
        model=_MODEL,
        ledger_path=tmp_path / "costs.csv",
        phase="ph",
        stage="§6",
        brain="BRAIN",
    )
    calls = client.aio.models.generate_content.await_args_list
    first, second = calls[0].kwargs, calls[1].kwargs
    assert first["config"].seed == cfg.seed
    assert second["config"].seed == cfg.seed + 1
    assert not first["contents"].rstrip().endswith("no prose, no preamble.")
    assert second["contents"].rstrip().endswith("no prose, no preamble.")
    assert second["contents"].startswith(first["contents"][:50])  # same body


async def test_validation_error_is_classified_logged_and_reraised(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A structurally malformed response raises pydantic ValidationError (the
    # most likely real bad-parse) — it must be classified + raised, same as a
    # None parse.
    logged: list[str] = []
    monkeypatch.setattr(
        review_mod,
        "log_claude_error",
        lambda classified, event, **kw: logged.append(event),
    )
    try:
        ReviewResult.model_validate({})
    except ValidationError as exc:
        verr = exc
    client = _client(verr)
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
    assert not (tmp_path / "c.csv").exists()


async def test_mixed_severity_findings_counted_in_ledger_and_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = MagicMock()
    monkeypatch.setattr(review_mod, "logger", log)
    result = ReviewResult(
        findings=[_finding("critical"), _finding("warning"), _finding("warning")],
        strengths=[],
        disagreements_with_author=[],
        verdict="significant_concerns",
    )
    ledger = tmp_path / "c.csv"
    await gemini_review(
        _INP,
        client=_client([_resp(result)]),
        config=GeminiConfig(),
        model=_MODEL,
        ledger_path=ledger,
        phase="ph",
        stage="§6",
        brain="BRAIN",
    )
    # findings_count is the second-to-last CSV column; status is the last.
    cols = ledger.read_text().splitlines()[1].split(",")
    assert cols[-2] == "3"
    assert cols[-1] == "ok"
    completed = next(
        c for c in log.info.call_args_list if c.args[0] == "gemini_review_completed"
    )
    assert completed.kwargs["findings_count"] == 3
    assert completed.kwargs["critical"] == 1
    assert completed.kwargs["warning"] == 2
    assert completed.kwargs["suggestion"] == 0


async def test_ledger_write_failure_keeps_the_paid_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A bookkeeping OSError (read-only mount / full disk) must NOT discard the
    # successful, billed review result — it is logged (→ error topic) instead.
    log = MagicMock()
    monkeypatch.setattr(review_mod, "logger", log)

    def _boom(path: Path, row: object) -> None:
        raise OSError("read-only file system")

    monkeypatch.setattr(review_mod, "append_ledger_row", _boom)
    out = await gemini_review(
        _INP,
        client=_client([_resp(_result())]),
        config=GeminiConfig(),
        model=_MODEL,
        ledger_path=tmp_path / "c.csv",
        phase="ph",
        stage="§6",
        brain="BRAIN",
    )
    assert out.verdict == "approved"
    assert log.exception.called
    events = [c.args[0] for c in log.info.call_args_list]
    assert "gemini_review_completed" in events


async def test_none_parsed_retries_then_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # stamina is disabled in tests (autouse) → one attempt, then the schema
    # error surfaces as GeminiReviewError. The unparseable 200 WAS billed → one
    # ledger row is written with status="unparseable" (cost not undercounted).
    logged: list[str] = []
    monkeypatch.setattr(
        review_mod,
        "log_claude_error",
        lambda classified, event, **kw: logged.append(event),
    )
    ledger = tmp_path / "c.csv"
    client = _client([_resp(None)])
    with pytest.raises(GeminiReviewError):
        await gemini_review(
            _INP,
            client=client,
            config=GeminiConfig(),
            model=_MODEL,
            ledger_path=ledger,
            phase="ph",
            stage="§6",
            brain="BRAIN",
        )
    assert "gemini_review_failed" in logged
    cols = ledger.read_text().splitlines()[1].split(",")
    assert cols[-1] == "unparseable"
    assert cols[-2] == "0"  # findings_count


async def test_findings_without_evidence_quote_are_dropped(tmp_path: Path) -> None:
    # The mandatory-evidence discipline is enforced in Python (a finding with a
    # blank quote is unverifiable) rather than via a risky schema min_length.
    result = ReviewResult(
        findings=[
            _finding("warning"),
            Finding(
                severity="warning",
                perspective="Consistency",
                location="§2",
                claim="c",
                evidence_quote="   ",
                proposed_fix="f",
                confidence="low",
            ),
        ],
        strengths=[],
        disagreements_with_author=[],
        verdict="approved",
    )
    out = await gemini_review(
        _INP,
        client=_client([_resp(result)]),
        config=GeminiConfig(),
        model=_MODEL,
        ledger_path=tmp_path / "c.csv",
        phase="ph",
        stage="§6",
        brain="BRAIN",
    )
    assert len(out.findings) == 1
    assert out.findings[0].evidence_quote == "q"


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
