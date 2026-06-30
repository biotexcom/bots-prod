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
from aiogram import Bot

from apps.call_bot.features.trainee.render_batch import render_batch_list
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from libs.core.config import Settings
from libs.repositories.protocols import ObzvonGateReader
from libs.templates.main_keyboard import ActiveTab

logger = structlog.get_logger(__name__)


class _ObzvonListSession(Protocol):
    """The session reads the rerender guard needs (narrow view of the session)."""

    async def get_main_msg_id(self, telegram_id: int) -> int | None: ...
    async def get_active_tab(self, telegram_id: int) -> ActiveTab | None: ...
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


async def recompute_and_rerender(
    telegram_id: int,
    *,
    gate: ObzvonGateReader,
    rerender: Callable[[int, bool], Awaitable[None]],
) -> bool:
    """Recompute the lock; re-render ONLY when the cached flag flips.

    Reads the previous cached flag (O(1)), recomputes, and re-renders the обзвон
    list only when `new != previous` — so a flip (red↔blue) repaints within ~1s
    while an unchanged flag never edits the message. Shared by the nightly sweep
    AND every обзвон-entry recompute. Returns the new flag (callers count locks).
    """
    previous = await gate.is_obzvon_locked(telegram_id)
    new = await gate.recompute(telegram_id)
    if new != previous:
        await rerender(telegram_id, new)
    return new


def make_obzvon_rerender(
    *,
    bot: Bot,
    session: RedisTraineeSession,
    call_state: RedisCallState,
    settings: Settings,
) -> Callable[[int, bool], Awaitable[None]]:
    """Build the shared rerender closure (guard + render_batch_list).

    No-op unless the trainee is on the обзвон LIST (not a card, обзвон tab,
    live main message) — never clobbers a card / another tab. Identical for the
    nightly sweep and every entry path.
    """

    async def rerender(telegram_id: int, locked: bool) -> None:
        main_msg_id = await obzvon_list_rerender_target(session, telegram_id)
        if main_msg_id is None:
            return
        batch = await session.get_batch(telegram_id) or []
        states = await call_state.get_batch_states(telegram_id, batch) if batch else {}
        fresh = await session.get_batch_ad_fresh(telegram_id)
        await render_batch_list(
            bot,
            telegram_id,
            batch,
            states,
            main_msg_id,
            webapp_url=settings.call.webapp_url,
            fresh_ad_ids=frozenset(fresh),
            locked=locked,
        )

    return rerender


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
    """Recompute every trainee's lock; re-render their obzvon list on a flip.

    Per-trainee try/except + logger.exception: one trainee's failure (DB blip,
    stale msg) is isolated so the rest of the sweep still runs (edge g). Delegates
    to the shared `recompute_and_rerender` so the sweep and on-entry recompute
    share one flip-only re-render path.
    """
    logger.info("obzvon_lock_sweep_started", trainees=len(trainee_ids))
    locked_count = 0
    errors = 0
    for tid in trainee_ids:
        try:
            locked = await recompute_and_rerender(tid, gate=gate, rerender=rerender)
            locked_count += int(locked)
        except Exception:
            errors += 1
            logger.exception("obzvon_lock_sweep_trainee_failed", manager_id=tid)
    if errors and errors == len(trainee_ids):
        # EVERY trainee failed (e.g. Redis/DB fully down) — one loud alert so the
        # wholesale outage is a single error-topic line, not N scattered
        # per-trainee ones that read like isolated blips.
        logger.error("obzvon_lock_sweep_all_failed", trainees=len(trainee_ids))
    logger.info(
        "obzvon_lock_sweep_completed",
        trainees=len(trainee_ids),
        locked_count=locked_count,
        errors=errors,
    )
    return SweepSummary(
        trainees=len(trainee_ids), locked_count=locked_count, errors=errors
    )
