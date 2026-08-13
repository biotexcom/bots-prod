"""Trial-run landing (D27.2) — the owner's two review runs.

The machine's first two repairing runs land on `selfheal/trial-run-<id>`
instead of `master`, so the owner reviews a real diff before the machine is
ever allowed to write to the branch he works on. He spends the counter by
saying ok; nothing here can hand it back.

Extracted from `conductor.py` to keep that module readable; the conductor
still owns WHEN these run. (The repo's 1000-line cap is real —
`tooling/dry/size_ratchet.py` enforces it — but it scans `apps/` and `libs/`
only, so nothing measures this package. Do not read the split as compliance
with a limit that does not reach here.)
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import structlog

from tooling.selfheal.engine.interlocks import TRIAL_RUNS_LEFT_KEY
from tooling.selfheal.engine.worktrees import (
    branch_for_trial,
    create_trial_worktree,
    remove_trial_worktree,
)
from tooling.selfheal.store import SelfhealStore

if TYPE_CHECKING:  # conductor imports THIS module — the arrow points one way.
    from pathlib import Path

    from tooling.selfheal.engine.conductor import ConductorConfig, _Tally

logger = structlog.get_logger(__name__)


async def open_trial_if_owed(
    config: ConductorConfig, store: SelfhealStore, run_id: int
) -> tuple[Path | None, str | None]:
    """Create this run's trial worktree while `trial_runs_left > 0` (D27.2).

    From CURRENT master every run, never a reused branch: a week-old trial
    branch conflicts and reports "trial complete" over an empty diff (G7).
    """
    left = trial_runs_left(await store.get_state(TRIAL_RUNS_LEFT_KEY))
    if left <= 0:
        return None, None
    logger.info("trial_landing_started", run_id=run_id, trial_runs_left=left)
    worktree = await asyncio.to_thread(
        create_trial_worktree, config.repo_root, run_id=run_id
    )
    return worktree, branch_for_trial(run_id)


async def close_trial(
    config: ConductorConfig, store: SelfhealStore, run_id: int, tally: _Tally
) -> None:
    """Remove the worktree, KEEP the branch, and spend one trial run.

    The counter is spent only when the run actually ATTEMPTED something — an
    empty Saturday must not burn one of the owner's two review runs.
    """
    if tally.trial_root is None:
        return
    await asyncio.to_thread(remove_trial_worktree, config.repo_root, tally.trial_root)
    if tally.planned > 0:
        left = trial_runs_left(await store.get_state(TRIAL_RUNS_LEFT_KEY))
        await store.set_state(
            TRIAL_RUNS_LEFT_KEY,
            str(max(0, left - 1)),
            reason=f"trial run {run_id} attempted {tally.planned} repair(s)",
            changed_by=f"run-{run_id}",
        )
    logger.info(
        "trial_landing_completed",
        run_id=run_id,
        trial_branch=tally.trial_branch,
        planned=tally.planned,
    )


def trial_runs_left(raw: str | None) -> int:
    """Read the counter defensively — an unset or junk value means NO trial."""
    if raw is None:
        return 0
    try:
        return int(raw)
    except ValueError:
        logger.warning("trial_counter_unparseable", value=raw[:40])
        return 0
