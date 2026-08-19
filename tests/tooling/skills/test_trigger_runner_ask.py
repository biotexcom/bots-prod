"""The trigger runner's SUBPROCESS half — `ask()`'s four outcomes.

`test_trigger_runner.py` deliberately spawns nothing real ("Nothing here
spawns `claude`"); this file is the other half, and it still spawns nothing
real either — `ask()` takes `claude_bin` as an override specifically so a
test can point it at a throwaway shell script instead of the real CLI. Before
this file, that seam was never used: `ask` and `run_bank` were not imported
by any test in the repo, so the launch-failure / non-zero-exit / timeout+kill
branches had zero coverage (grep at 2026-08-18 confirms; verified by editing
each branch locally and watching the rest of the selfheal+skills suite stay
green regardless).
"""

from __future__ import annotations

import asyncio
import stat
from pathlib import Path

import pytest

from tooling.skills.trigger_bank.runner import Answer, BankQuestion, ask

pytestmark = pytest.mark.timeout(30)


def _fake_bin(tmp_path: Path, name: str, script: str) -> str:
    """A throwaway executable standing in for the real `claude` CLI."""
    path = tmp_path / name
    path.write_text(f"#!/bin/bash\n{script}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


def _question() -> BankQuestion:
    return BankQuestion("hello", should_trigger=True, target="docker-patterns")


async def test_a_successful_run_is_parsed_and_carries_no_error(
    tmp_path: Path,
) -> None:
    claude_bin = _fake_bin(
        tmp_path,
        "ok.sh",
        'echo \'{"type":"assistant","message":{"content":['
        '{"type":"tool_use","name":"Skill","input":{"skill":"docker-patterns"}}'
        "]}}'",
    )

    answer = await ask(
        _question(), project=tmp_path, model="haiku", claude_bin=claude_bin
    )

    assert answer == Answer(_question(), ("docker-patterns",), "haiku", error=None)


async def test_a_nonzero_exit_is_recorded_as_an_error_not_raised(
    tmp_path: Path,
) -> None:
    claude_bin = _fake_bin(tmp_path, "boom.sh", "echo oops >&2\nexit 1")

    answer = await ask(
        _question(), project=tmp_path, model="haiku", claude_bin=claude_bin
    )

    assert answer.error == "exit 1"
    assert answer.opened == ()


async def test_a_hung_process_is_killed_at_the_timeout(tmp_path: Path) -> None:
    """The `timeout_s` path: `proc.kill()` + `proc.wait()`, error='timeout'.

    A hung `claude` subprocess must not hang the whole bank run — this is
    the ONLY thing standing between one stuck question and `run_bank` never
    finishing (the semaphore-gated TaskGroup has no other cap in play).

    The fake binary uses `exec sleep 30`, replacing the shell in place, so
    the killed process is a single PID with no un-exec'd child of its own —
    the same shape as the real `claude` ELF binary. NOTE (found writing this
    test, not asserted by it): a fake WITHOUT `exec` — plain `sleep 30`,
    where bash forks and blocks in a synchronous wait on its own child —
    made `proc.kill()` + `await proc.wait()` hang past 30s in this sandbox,
    reproduced independently of this repo's code with a bare asyncio script.
    Worth a live check in the real deploy target if `claude_bin` is ever
    pointed at a wrapper SCRIPT instead of the compiled binary.
    """
    claude_bin = _fake_bin(tmp_path, "hang.sh", "exec sleep 30")

    answer = await asyncio.wait_for(
        ask(
            _question(),
            project=tmp_path,
            model="haiku",
            claude_bin=claude_bin,
            timeout_s=1,
        ),
        timeout=10,
    )

    assert answer.error == "timeout"
    assert answer.opened == ()


async def test_a_missing_binary_fails_the_one_question_not_the_run(
    tmp_path: Path,
) -> None:
    """`OSError` at launch (missing/unexecutable binary) is caught and
    reported per-question — `run_bank` must keep asking the rest."""
    answer = await ask(
        _question(),
        project=tmp_path,
        model="haiku",
        claude_bin=str(tmp_path / "does-not-exist"),
    )

    assert answer.error is not None
    assert answer.error.startswith("launch:")
    assert answer.opened == ()
