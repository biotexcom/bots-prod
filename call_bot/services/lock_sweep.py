"""Nightly obzvon-lock sweep body (testable, framework-free).

Recompute every active trainee's obzvon lock once per night (Tashkent midnight)
and re-render their obzvon list so a roster that went overdue at midnight turns
red on its own. One trainee's failure must NOT abort the sweep.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import structlog

from libs.repositories.protocols import ObzvonGateReader

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class SweepSummary:
    trainees: int
    locked_count: int
    errors: int


async def run_lock_sweep(
    *,
    trainee_ids: list[int],
    gate: ObzvonGateReader,
    rerender: Callable[[int, bool], Awaitable[None]],
) -> SweepSummary:
    """Recompute every trainee's lock; re-render their obzvon list.

    Per-trainee try/except + logger.exception: one trainee's failure (DB blip,
    stale msg) is isolated so the rest of the sweep still runs (edge g).
    """
    logger.info("obzvon_lock_sweep_started", trainees=len(trainee_ids))
    locked_count = 0
    errors = 0
    for tid in trainee_ids:
        try:
            locked = await gate.recompute(tid)
            locked_count += int(locked)
            await rerender(tid, locked)
        except Exception:
            errors += 1
            logger.exception("obzvon_lock_sweep_trainee_failed", manager_id=tid)
    logger.info(
        "obzvon_lock_sweep_completed",
        trainees=len(trainee_ids),
        locked_count=locked_count,
        errors=errors,
    )
    return SweepSummary(
        trainees=len(trainee_ids), locked_count=locked_count, errors=errors
    )
