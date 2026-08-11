"""The startup janitor: reap dead runs, stale worktrees, old spill files."""

from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import asyncpg
import pytest
import structlog

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine import janitor as janitor_mod
from tooling.selfheal.engine.janitor import (
    pid_is_alive,
    reap_stale_runs,
    run_janitor,
    sweep_spill_files,
    sweep_stale_worktrees,
)
from tooling.selfheal.engine.worktrees import (
    create_fixer_worktree,
    create_trial_worktree,
)
from tooling.selfheal.store import SelfhealStore

_INSERT_RUN = (
    "INSERT INTO runs (run_type, triggered_by, status, started_at, pid) "
    "VALUES ('saturday', 'timer', 'running', $1, $2) RETURNING id"
)


def _dead_pid() -> int:
    """A pid that has certainly exited and been reaped."""
    proc = subprocess.Popen(["true"])
    proc.wait()
    return proc.pid


@pytest.mark.parametrize(
    ("pid_factory", "alive"),
    [
        (lambda: None, False),
        (os.getpid, True),
        (_dead_pid, False),
    ],
    ids=["null", "self", "dead"],
)
def test_pid_liveness_truth_table(pid_factory: object, alive: bool) -> None:
    assert pid_is_alive(pid_factory()) is alive  # type: ignore[operator]


def test_a_foreign_users_pid_counts_as_alive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`PermissionError` = the process EXISTS, just not ours to signal — the
    fail-closed direction that never reaps a live run (janitor docstring).
    The suite runs as root, so the branch is only reachable by patching."""

    def _deny(pid: int, sig: int) -> None:
        raise PermissionError

    monkeypatch.setattr(os, "kill", _deny)
    assert pid_is_alive(12345) is True


async def test_reap_closes_only_dead_and_old_running_rows(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    old = datetime.now(UTC) - timedelta(hours=2)
    fresh = datetime.now(UTC)
    zombie = await selfheal_pool.fetchval(_INSERT_RUN, old, None)
    young = await selfheal_pool.fetchval(_INSERT_RUN, fresh, None)
    mine = await selfheal_pool.fetchval(_INSERT_RUN, old, os.getpid())
    dead = await selfheal_pool.fetchval(_INSERT_RUN, old, _dead_pid())

    reaped = await reap_stale_runs(selfheal_pool, store)

    assert reaped == 2
    rows = {
        row["id"]: row
        for row in await selfheal_pool.fetch(
            "SELECT id, status, finished_at, meta FROM runs"
        )
    }
    for run_id in (zombie, dead):
        assert rows[run_id]["status"] == "failed"
        assert rows[run_id]["finished_at"] is not None
        assert "janitor" in str(rows[run_id]["meta"]["failed_by"])
    for run_id in (young, mine):
        assert rows[run_id]["status"] == "running"
        assert rows[run_id]["finished_at"] is None


def test_worktree_sweep_removes_fixer_trees_and_keeps_trial_branches(
    git_sandbox: Path,
) -> None:
    create_fixer_worktree(git_sandbox, run_id=9, worker_n=0, artifact_path="art/x.md")
    create_trial_worktree(git_sandbox, run_id=9)

    removed = sweep_stale_worktrees(git_sandbox)

    assert len(removed) == 2
    listed = subprocess.run(
        ["git", "-C", str(git_sandbox), "worktree", "list"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "selfheal-fixer-9-0" not in listed
    assert "selfheal-trial-9" not in listed
    branches = subprocess.run(
        ["git", "-C", str(git_sandbox), "branch", "--list", "selfheal/*"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "selfheal/fix-9-0" not in branches
    # The trial BRANCH is the deliverable — only its worktree is swept.
    assert "selfheal/trial-run-9" in branches


def test_spill_sweep_unlinks_only_old_files(tmp_path: Path) -> None:
    spill = tmp_path / "work-orders"
    spill.mkdir()
    old = spill / "old.md"
    fresh = spill / "fresh.md"
    old.write_text("x", encoding="utf-8")
    fresh.write_text("y", encoding="utf-8")
    stale = (datetime.now(UTC) - timedelta(hours=30)).timestamp()
    os.utime(old, (stale, stale))

    unlinked = sweep_spill_files(datetime.now(UTC), spill_dir=spill)

    assert unlinked == 1
    assert not old.exists()
    assert fresh.exists()


@pytest.mark.parametrize(
    ("step", "failed_event"),
    [
        ("reap_stale_runs", "janitor_reap_failed"),
        ("sweep_stale_worktrees", "janitor_worktree_sweep_failed"),
        ("sweep_spill_files", "janitor_spill_sweep_failed"),
    ],
)
async def test_a_janitor_step_failure_never_propagates(
    selfheal_pool: asyncpg.Pool,
    git_sandbox: Path,
    monkeypatch: pytest.MonkeyPatch,
    step: str,
    failed_event: str,
) -> None:
    # Each of the THREE sweeps has its own guard — losing any one of them
    # would crash Saturday's startup on that sweep's first real error
    # (post-work test review: only the reaper's guard was pinned).
    await run_selfheal_migrations(selfheal_pool)

    def _boom(*_args: object, **_kwargs: object) -> int:
        raise RuntimeError(f"{step} exploded")

    async def _aboom(*_args: object, **_kwargs: object) -> int:
        raise RuntimeError(f"{step} exploded")

    monkeypatch.setattr(
        janitor_mod, step, _aboom if step == "reap_stale_runs" else _boom
    )

    with structlog.testing.capture_logs() as logs:
        await run_janitor(
            selfheal_pool, SelfhealStore(selfheal_pool), repo_root=git_sandbox
        )

    events = [entry["event"] for entry in logs]
    assert failed_event in events
    assert "janitor_completed" in events
