"""Nightly obzvon-lock sweep body (testable, framework-free).

Recompute every active trainee's obzvon lock once per night (Tashkent midnight)
and re-render their obzvon list so a roster that went overdue at midnight turns
red on its own. One trainee's failure must NOT abort the sweep.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

import structlog

from libs.repositories.protocols import ObzvonGateReader

logger = structlog.get_logger(__name__)


class _ObzvonListSession(Protocol):
    """The session reads the rerender guard needs (narrow view of the session)."""

    async def get_main_msg_id(self, telegram_id: int) -> int | None: ...
    async def get_active_tab(self, telegram_id: int) -> str | None: ...
    async def get_current_contact_id(self, telegram_id: int) -> int | None: ...


async def obzvon_list_rerender_target(
    session: _ObzvonListSession, telegram_id: int
) -> int | None:
    """The trainee's main-message id IFF they are sitting on the obzvon LIST.

    Returns the id only when there is a live main message, the obzvon tab is
    active, and no card is open — otherwise None. The nightly sweep edits only
    this surface: a card open or another tab active means a midnight edit would
    clobber it; no main message means there is nothing to edit. Extracted from
    the sweep closure so the guard (which decides whether a trainee's screen is
    touched at midnight) is unit-testable.
    """
    main_msg_id = await session.get_main_msg_id(telegram_id)
    if main_msg_id is None:
        return None
    if await session.get_active_tab(telegram_id) != "obzvon":
        return None
    if await session.get_current_contact_id(telegram_id) is not None:
        return None
    return main_msg_id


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
