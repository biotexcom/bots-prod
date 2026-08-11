"""The launch-path smoke probe that decides whether Saturday may spend."""

from __future__ import annotations

from pathlib import Path

import pytest

from tooling.selfheal.engine import preflight as preflight_mod
from tooling.selfheal.engine.claude_proc import ClaudeOutcome
from tooling.selfheal.engine.preflight import run_preflight


def _failed(error: str) -> ClaudeOutcome:
    return ClaudeOutcome(
        ok=False,
        session_id=None,
        cost_usd=0.0,
        tokens=0,
        num_turns=0,
        result_text="",
        raw=None,
        error=error,
    )


async def test_a_healthy_binary_answers_ok(claude_shim: Path, tmp_path: Path) -> None:
    verdict, outcome = await run_preflight(
        repo_root=tmp_path, claude_bin=str(claude_shim)
    )

    assert verdict.kind == "ok"
    # The caller charges the probe's real spend to the run's tally.
    assert outcome.cost_usd == 0.05


async def test_a_dead_launch_path_is_classified_dead(
    claude_shim: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLAUDE_SHIM_PREFLIGHT", "crash")
    monkeypatch.setattr(preflight_mod, "PREFLIGHT_RETRY_DELAY_S", 0)

    verdict, _ = await run_preflight(repo_root=tmp_path, claude_bin=str(claude_shim))

    assert verdict.kind == "dead"
    # The process output rides in the detail, or the deferral says nothing.
    assert "exit 3" in verdict.detail


async def test_a_rate_limit_answer_is_classified_rate_limited(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _limited(*_args: object, **_kwargs: object) -> ClaudeOutcome:
        return _failed("exit 1: Claude AI usage limit reached")

    monkeypatch.setattr(preflight_mod, "run_claude", _limited)
    monkeypatch.setattr(preflight_mod, "PREFLIGHT_RETRY_DELAY_S", 0)

    verdict, _ = await run_preflight(repo_root=tmp_path, claude_bin="unused")

    # A rate limit is a WAIT, not a dead machine — the deferral names it so.
    assert verdict.kind == "rate_limited"


async def test_the_probe_retries_exactly_once_before_giving_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    async def _counting(*_args: object, **_kwargs: object) -> ClaudeOutcome:
        calls.append("run")
        return _failed("exit 1: boom")

    monkeypatch.setattr(preflight_mod, "run_claude", _counting)
    monkeypatch.setattr(preflight_mod, "PREFLIGHT_RETRY_DELAY_S", 0)

    verdict, _ = await run_preflight(repo_root=tmp_path, claude_bin="unused")

    # A network blip must not cost a week; two deaths in a row are the answer.
    assert len(calls) == 2
    assert verdict.kind == "dead"


async def test_a_second_try_that_succeeds_reports_ok(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    async def _flaky(*_args: object, **_kwargs: object) -> ClaudeOutcome:
        calls.append("run")
        if len(calls) == 1:
            return _failed("exit 1: transient")
        return ClaudeOutcome(
            ok=True,
            session_id="s",
            cost_usd=0.01,
            tokens=15,
            num_turns=1,
            result_text="OK",
            raw=None,
            error=None,
        )

    monkeypatch.setattr(preflight_mod, "run_claude", _flaky)
    monkeypatch.setattr(preflight_mod, "PREFLIGHT_RETRY_DELAY_S", 0)

    verdict, outcome = await run_preflight(repo_root=tmp_path, claude_bin="unused")

    assert verdict.kind == "ok"
    assert outcome.tokens == 15
    assert len(calls) == 2
