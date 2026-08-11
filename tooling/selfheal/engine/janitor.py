"""The startup janitor — reap what a dead run left behind (design ee25a8030 §4.4).

Runs at the top of every conductor pass, under the run lock, so nothing it
touches can belong to a LIVE conductor. Three independent steps, each guarded
on its own: a janitor failure logs and never blocks the run it precedes.

PID liveness is the primary check, never heartbeat staleness alone: a paused
but living process keeps its row, and `PermissionError` (a pid owned by
another user) counts as ALIVE — fail-closed in the direction that never
corrupts accounting.
"""

from __future__ import annotations

import os
import re
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import asyncpg
import structlog

from tooling.selfheal.engine.claude_proc import SPILL_DIR
from tooling.selfheal.engine.worktrees import (
    branch_for_fixer,
    remove_fixer_worktree,
    remove_trial_worktree,
)
from tooling.selfheal.store import RunResult, SelfhealStore

logger = structlog.get_logger(__name__)

#: A run row younger than this is never reaped, whatever its pid says — the
#: margin covers the seconds between `insert_run` and the first heartbeat.
STALE_RUN_MINUTES = 10
#: A run lives <= 3 h (the wall clock), so a day-old work-order spill can only
#: be an OOM/SIGKILL leftover: `run_claude` unlinks its own in a `finally`.
SPILL_MAX_AGE_H = 24

_REAP_REASON = "startup janitor: process dead, row reaped"
_FIXER_WORKTREE_RE = re.compile(r"^selfheal-fixer-(\d+)-(\d+)$")
_TRIAL_WORKTREE_RE = re.compile(r"^selfheal-trial-(\d+)$")

_SELECT_STALE_RUNS = """\
SELECT id, pid FROM runs
WHERE status = 'running'
  AND started_at < now() - make_interval(mins => $1)
ORDER BY id
"""


def pid_is_alive(pid: int | None) -> bool:
    """Is that process still running? A NULL pid is never alive."""
    if pid is None:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # Someone else's process — alive, just not ours to signal.
        return True
    return True


async def reap_stale_runs(pool: asyncpg.Pool, store: SelfhealStore) -> int:
    """Close every `running` row whose process is gone; return how many."""
    rows = await pool.fetch(_SELECT_STALE_RUNS, STALE_RUN_MINUTES)
    reaped = 0
    for row in rows:
        if pid_is_alive(row["pid"]):
            continue
        try:
            await store.finish_run(
                row["id"],
                RunResult(
                    status="failed",
                    planned=0,
                    done=0,
                    skipped=0,
                    limit_hit=None,
                    tokens=0,
                    cost_usd=0.0,
                    meta={"failed_by": _REAP_REASON},
                ),
            )
        except asyncpg.PostgresError:
            # One unreapable row must not blind the sweep on the others —
            # the `sweep_spill_files` per-item pattern, with the row NAMED.
            logger.exception("janitor_reap_row_failed", reaped_run_id=row["id"])
            continue
        reaped += 1
        logger.warning("janitor_reaped_run", reaped_run_id=row["id"], pid=row["pid"])
    return reaped


def _worktree_paths(repo_root: Path) -> tuple[Path, ...]:
    """Every worktree git knows about, from the porcelain listing."""
    listed = subprocess.run(
        ["git", "-C", str(repo_root), "worktree", "list", "--porcelain"],
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode != 0:
        logger.warning("janitor_worktree_list_failed", stderr=listed.stderr[:300])
        return ()
    return tuple(
        Path(line.removeprefix("worktree ").strip())
        for line in listed.stdout.splitlines()
        if line.startswith("worktree ")
    )


def sweep_stale_worktrees(repo_root: Path) -> tuple[str, ...]:
    """Remove leftover fixer/trial worktrees; return what was removed.

    A fixer worktree takes its BRANCH with it (the run that owned it is gone);
    a trial worktree does not — the trial branch is the run's deliverable and
    only the owner retires it (`remove_trial_worktree` precedent).
    """
    removed: list[str] = []
    for worktree in _worktree_paths(repo_root):
        fixer = _FIXER_WORKTREE_RE.match(worktree.name)
        try:
            if fixer is not None:
                remove_fixer_worktree(
                    repo_root,
                    worktree,
                    branch_for_fixer(int(fixer.group(1)), int(fixer.group(2))),
                )
            elif _TRIAL_WORKTREE_RE.match(worktree.name) is not None:
                remove_trial_worktree(repo_root, worktree)
            else:
                continue
        except (OSError, subprocess.SubprocessError):
            # One stuck worktree must not blind the sweep on the others —
            # the `sweep_spill_files` per-item pattern, with the tree NAMED.
            logger.exception("janitor_worktree_remove_failed", worktree=worktree.name)
            continue
        removed.append(worktree.name)
        logger.warning("janitor_removed_worktree", worktree=worktree.name)
    return tuple(removed)


def sweep_spill_files(now: datetime, *, spill_dir: Path = SPILL_DIR) -> int:
    """Unlink work-order spills older than `SPILL_MAX_AGE_H`; return how many."""
    if not spill_dir.is_dir():
        return 0
    cutoff = (now - timedelta(hours=SPILL_MAX_AGE_H)).timestamp()
    unlinked = 0
    for path in sorted(spill_dir.iterdir()):
        try:
            if not path.is_file() or path.stat().st_mtime >= cutoff:
                continue
            path.unlink()
        except OSError as exc:
            # A spill we cannot read or remove is not worth a failed sweep.
            logger.warning(
                "janitor_spill_unlink_failed", path=str(path), detail=str(exc)
            )
            continue
        unlinked += 1
        logger.info("janitor_removed_spill", path=str(path))
    return unlinked


async def run_janitor(
    pool: asyncpg.Pool, store: SelfhealStore, *, repo_root: Path
) -> None:
    """Run all three sweeps, each guarded; this function never raises."""
    logger.info("janitor_started")
    reaped = 0
    worktrees: tuple[str, ...] = ()
    spills = 0
    try:
        reaped = await reap_stale_runs(pool, store)
    except Exception:
        logger.exception("janitor_reap_failed")
    try:
        worktrees = sweep_stale_worktrees(repo_root)
    except Exception:
        logger.exception("janitor_worktree_sweep_failed")
    try:
        spills = sweep_spill_files(datetime.now(UTC))
    except Exception:
        logger.exception("janitor_spill_sweep_failed")
    logger.info(
        "janitor_completed",
        reaped=reaped,
        worktrees=len(worktrees),
        spills=spills,
    )
