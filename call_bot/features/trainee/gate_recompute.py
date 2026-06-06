"""Fire-and-forget obzvon-lock recompute (off the manager's critical path).

The cached flag is READ on every obzvon entry and REFRESHED here so it self-heals
exactly where it matters (a trainee fixes a girl → switches to Обзвон → entry
recompute unlocks). Strong-ref set + done-callback per async-python-patterns so
the task is never GC'd mid-flight and its errors surface (→ error topic).
"""

from __future__ import annotations

import asyncio

import structlog

from libs.repositories.protocols import ObzvonGateReader

logger = structlog.get_logger(__name__)

_pending: set[asyncio.Task[bool]] = set()


def _on_done(task: asyncio.Task[bool]) -> None:
    _pending.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error("obzvon_lock_recompute_task_failed", exc_info=task.exception())


def fire_and_forget_recompute(gate: ObzvonGateReader, telegram_id: int) -> None:
    """Recompute the trainee's obzvon lock in the background (never blocks UI)."""
    task = asyncio.create_task(
        gate.recompute(telegram_id), name=f"gate-recompute-{telegram_id}"
    )
    _pending.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_recomputes() -> None:
    """Await all pending recompute tasks. For tests + E2E teardown."""
    if _pending:
        await asyncio.gather(*_pending, return_exceptions=True)
