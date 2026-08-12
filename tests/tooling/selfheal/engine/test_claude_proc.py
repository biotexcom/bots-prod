"""The CLI subprocess runner: real accounting, fail-closed on everything else."""

from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path

import pytest

from tooling.selfheal.engine.claude_proc import (
    ClaudeOutcome,
    _parse_outcome,
    is_env_death,
    run_claude,
)
from tooling.selfheal.engine.launchers import Launch


def _launch(cwd: Path, mode: str, *, timeout_s: int = 30) -> Launch:
    return Launch(
        argv=("claude", "-p", "x", "--output-format", "json"),
        env_extra={"CLAUDE_SHIM_MODE": mode},
        cwd=cwd,
        timeout_s=timeout_s,
    )


async def test_ok_mode_parses_real_cost_tokens_and_session(
    claude_shim: Path, tmp_path: Path
) -> None:
    outcome = await run_claude(_launch(tmp_path, "ok"), claude_bin=str(claude_shim))
    assert outcome.ok is True
    assert outcome.cost_usd == 0.05
    assert outcome.tokens == 15  # inputTokens 10 + outputTokens 5 (D20-13)
    assert outcome.session_id == "00000000-0000-0000-0000-000000000001"
    assert outcome.num_turns == 1
    assert outcome.result_text == "done"
    assert outcome.error is None


async def test_garbage_output_fails_closed(claude_shim: Path, tmp_path: Path) -> None:
    outcome = await run_claude(
        _launch(tmp_path, "garbage"), claude_bin=str(claude_shim)
    )
    assert outcome.ok is False
    assert outcome.error is not None and "parse" in outcome.error


async def test_is_error_payload_is_not_ok(claude_shim: Path, tmp_path: Path) -> None:
    outcome = await run_claude(_launch(tmp_path, "error"), claude_bin=str(claude_shim))
    assert outcome.ok is False


def test_payload_missing_is_error_field_fails_closed() -> None:
    # A result object that never says is_error must be treated as an error —
    # the conductor never "assumes green" (module contract).
    outcome = _parse_outcome('{"result": "looks fine", "num_turns": 1}')
    assert outcome.ok is False


async def test_hang_times_out_and_kills_the_whole_process_group(
    claude_shim: Path, tmp_path: Path
) -> None:
    # The shim's `sleep` is a GRANDCHILD holding the inherited pipes: killing
    # only the parent both leaks it and hangs `proc.wait()` forever. The
    # 5 s outer guard fails the test if the runner ever regresses to that.
    outcome = await asyncio.wait_for(
        run_claude(_launch(tmp_path, "hang", timeout_s=1), claude_bin=str(claude_shim)),
        timeout=5,
    )
    assert outcome.ok is False
    assert outcome.error == "timeout"
    survivors = subprocess.run(
        ["pgrep", "-f", "sleep 3671"], capture_output=True, text=True, check=False
    )
    assert survivors.stdout.split() == []


async def test_nonzero_exit_fails_closed(claude_shim: Path, tmp_path: Path) -> None:
    # A process-level crash (bad flags, OOM-kill) is distinct from an
    # is_error payload — it must fail closed with the exit code as reason.
    outcome = await run_claude(_launch(tmp_path, "crash"), claude_bin=str(claude_shim))
    assert outcome.ok is False
    assert outcome.error is not None and outcome.error.startswith("exit 3")
    assert outcome.cost_usd == 0.0 and outcome.tokens == 0


async def test_a_nonzero_exit_carries_the_process_output_in_the_error(
    claude_shim: Path, tmp_path: Path
) -> None:
    """The preflight classifier reads `error` — a bare code says nothing.

    Run 71 died `exit 1` twelve times over and the reason (the CLI's own
    root-check line) was only in the log, never on the outcome, so nothing
    downstream could tell a rate limit from a dead credential.
    """
    outcome = await run_claude(_launch(tmp_path, "crash"), claude_bin=str(claude_shim))
    assert outcome.error is not None
    assert outcome.error.startswith("exit 3")
    assert "segfault-ish" in outcome.error


def test_small_argv_is_never_spilled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tooling.selfheal.engine import claude_proc

    monkeypatch.setattr(claude_proc, "SPILL_DIR", tmp_path / "orders")
    argv = ("claude", "-p", "a short prompt", "--output-format", "json")
    swapped, spilled = claude_proc._spill_oversized_args(argv)
    assert swapped == argv
    assert spilled == ()
    assert not (tmp_path / "orders").exists()


def test_oversized_argv_element_spills_to_a_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # run 73 (repair 764): a >128KiB work order died at spawn with
    # "Argument list too long" — Linux caps ONE execve argument at
    # MAX_ARG_STRLEN. The spill moves it into a file + a short pointer.
    from tooling.selfheal.engine import claude_proc

    monkeypatch.setattr(claude_proc, "SPILL_DIR", tmp_path / "orders")
    huge = "x" * 200_000
    argv = ("claude", "-p", huge, "--output-format", "json")
    swapped, spilled = claude_proc._spill_oversized_args(argv)
    assert len(spilled) == 1
    assert spilled[0].read_text() == huge
    # shared /tmp hygiene: owner-only dir and file
    assert spilled[0].stat().st_mode & 0o777 == 0o600
    assert spilled[0].parent.stat().st_mode & 0o777 == 0o700
    assert str(spilled[0]) in swapped[2]
    assert len(swapped[2].encode()) < 2_000
    assert swapped[-2:] == ("--add-dir", str(tmp_path / "orders"))
    assert swapped[0] == "claude" and swapped[1] == "-p"


async def test_run_claude_spills_and_cleans_up(
    claude_shim: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tooling.selfheal.engine import claude_proc

    monkeypatch.setattr(claude_proc, "SPILL_DIR", tmp_path / "orders")
    launch = Launch(
        argv=("claude", "-p", "y" * 200_000, "--output-format", "json"),
        env_extra={"CLAUDE_SHIM_MODE": "ok"},
        cwd=tmp_path,
        timeout_s=30,
    )
    outcome = await run_claude(launch, claude_bin=str(claude_shim))
    assert outcome.ok is True
    # the spill file must not outlive the subprocess (temp litter builds up
    # over a Saturday run otherwise)
    assert list((tmp_path / "orders").glob("*")) == []


@pytest.mark.parametrize(
    ("ok", "tokens", "error", "expected"),
    [
        (True, 15, None, False),  # a working session is never an env death
        (False, 0, "timeout", False),  # 45 minutes of real work — a real attempt
        (False, 0, "exit 1: root check", True),  # died at spawn, paid nothing
        (False, 15, "is_error", False),  # worked, then failed — a real attempt
    ],
    ids=["ok", "timeout", "spawn-death", "real-failure"],
)
def test_is_env_death_truth_table(
    ok: bool, tokens: int, error: str | None, expected: bool
) -> None:
    outcome = ClaudeOutcome(
        ok=ok,
        session_id=None,
        cost_usd=0.0,
        tokens=tokens,
        num_turns=0,
        result_text="",
        raw=None,
        error=error,
    )

    assert is_env_death(outcome) is expected


@pytest.mark.parametrize(
    ("cost", "turns", "expected"),
    [(1.77, 16, False), (0.0, 3, False), (0.0, 0, True)],
    ids=["spent-money", "took-turns", "truly-dead"],
)
def test_partial_progress_outranks_the_empty_token_counter(
    cost: float, turns: int, expected: bool
) -> None:
    """Run 77: repairs 772/773 ran 16 and 25 turns and spent ~$1.7 each, then
    hit their own budget cap mid tool_use. The CLI's error envelope leaves the
    TOKEN counter at 0 on that path, so `tokens == 0` read two real attempts as
    spawn deaths and two-in-a-row aborted a healthy run.

    Classify on explicit signals (Kubernetes podFailurePolicy reads the exit
    code/reason; Temporal separates application from platform failure), never
    on an absent metric — that is the sentinel-value trap: 0 means both «spent
    nothing» and «never filled in».
    """
    outcome = ClaudeOutcome(
        ok=False,
        session_id=None,
        cost_usd=cost,
        tokens=0,
        num_turns=turns,
        result_text="",
        raw=None,
        error="exit 1: budget",
    )

    assert is_env_death(outcome) is expected


async def test_a_nonzero_exit_keeps_the_envelopes_cost_and_turns(
    claude_shim: Path, tmp_path: Path
) -> None:
    """The CLI ships cost/turns in its error envelope — read them instead of
    inferring death from the token field it never fills on that path."""
    outcome = await run_claude(_launch(tmp_path, "budget"), claude_bin=str(claude_shim))

    assert outcome.ok is False
    assert outcome.cost_usd > 0
    assert outcome.num_turns > 0
    assert is_env_death(outcome) is False
