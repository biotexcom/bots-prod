"""What BOTH lanes do after an environment death (design §4.3).

The repo lane and the home lane die the same way — run 71 burned attempts in
each of them — so the bookkeeping lives here once: count it on the row, park
a row that keeps killing the CLI, and blow the run-level fuse when two deaths
follow each other. `is_env_death` and the two caps live beside the outcome
they read, in `claude_proc`.

Takes the four things both contexts already carry rather than a context
object: `_RunContext` and `HomeContext` are deliberately different shapes, and
neither may import the other.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import asyncpg
import structlog

from tooling.selfheal.engine.claude_proc import (
    CONSECUTIVE_ENV_DEATHS_ABORT,
    ENV_DEATH_CAP,
)
from tooling.selfheal.engine.repair_queue import QueuedRepair
from tooling.selfheal.store import AttemptResult, SelfhealStore

if TYPE_CHECKING:  # both lanes' runtimes import THIS module — one-way arrow.
    from tooling.selfheal.engine.conductor import _Tally

logger = structlog.get_logger(__name__)

_READ_DEATHS = (
    "SELECT coalesce((meta ->> 'env_deaths')::int, 0) FROM repairs WHERE id = $1"
)


async def note_env_death(
    store: SelfhealStore,
    pool: asyncpg.Pool,
    repair: QueuedRepair,
    *,
    run_id: int,
    tally: _Tally,
) -> None:
    """Count one environment death: per-row cap first, then the run fuse."""
    tally.env_deaths_in_a_row += 1
    previous: int | None = await pool.fetchval(_READ_DEATHS, repair.repair_id)
    deaths = (previous or 0) + 1
    await store.merge_repair_meta(
        repair.repair_id, {"env_deaths": deaths, "last_env_death_run": run_id}
    )
    logger.warning("repair_env_death", repair_id=repair.repair_id, env_deaths=deaths)
    if deaths >= ENV_DEATH_CAP:
        await _park_poisoned_row(store, repair, run_id=run_id)
    if tally.env_deaths_in_a_row >= CONSECUTIVE_ENV_DEATHS_ABORT:
        # Not a poisoned row — a dead environment. Stop rather than march the
        # rest of the queue through it.
        tally.limit_hit = "env"
        logger.warning("run_aborted_env_deaths", in_a_row=tally.env_deaths_in_a_row)


async def _park_poisoned_row(
    store: SelfhealStore, repair: QueuedRepair, *, run_id: int
) -> None:
    """Take a row that keeps killing the CLI out of the queue, by name."""
    await store.record_attempt_result(
        repair.repair_id,
        AttemptResult(
            # attempts UNCHANGED: the row was never actually attempted.
            attempts=repair.attempts,
            status="waiting",
            run_id=run_id,
            tokens=0,
            cost_usd=0.0,
            verdict="red",
        ),
    )
    await store.merge_repair_meta(repair.repair_id, {"env_death_cap": True})
    logger.warning("env_death_cap_reached", repair_id=repair.repair_id)
