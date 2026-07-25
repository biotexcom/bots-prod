"""LabSendWatchmanService — the F2-29 background surface poster + F2-01
one-page-per-stuck-row escalation for lab sends.

`create_send` no longer blocks the confirming manager on the board-card POST
(a network blip during `send_photo` has no session-level retry —
`libs.telegram.transient_retry` deliberately excludes SEND methods). This
module fires the FIRST attempt supervised-background (swallows EXPECTED
Telegram transients at WARNING — never a page on attempt one) and the
periodic sweep (`run_sweep_once`, scheduled_jobs.py) is the SOLE escalation:
a send whose board card is still missing 10 minutes after creation pages the
error topic ONCE (mirrors `apps/potential/services/doctor_dispatch.py`'s
`_page_row` re-arm contract exactly).

`ensure_surface` is a bound `Callable[[int], Awaitable[None]]`
(`SendService.ensure_send_surface`), not a `SendService` instance — this
module never imports `send_service.py` at all (the DI provider binds the
method), sidestepping the import cycle entirely rather than relying on
`TYPE_CHECKING`.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import timedelta

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramRetryAfter,
    TelegramServerError,
)

from apps.lab.repositories.lab_repo import LabRepository
from libs.core.timezone import now_tashkent

logger = structlog.get_logger(__name__)

_IN_FLIGHT_WINDOW = timedelta(minutes=2)
_STALE_AFTER = timedelta(minutes=10)  # owner-decided verbatim (ledger F2-29)

_TRANSIENT = (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
    TelegramNetworkError,
    TelegramServerError,
    TelegramRetryAfter,
)

_SURFACE_TASKS: set[asyncio.Task[None]] = set()


def _log_surface_task(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        # Only an UNEXPECTED exception (a bug) reaches here — _attempt_surface
        # already swallowed every routine Telegram transient (Clarify 2).
        logger.error("lab_send_surface_task_failed", error=str(exc), exc_info=exc)


async def _attempt_surface(
    ensure_surface: Callable[[int], Awaitable[None]], send_id: int
) -> None:
    try:
        await ensure_surface(send_id)
    except _TRANSIENT as exc:
        logger.warning(
            "lab_send_surface_inline_attempt_failed", send_id=send_id, error=str(exc)
        )


def fire_lab_surface(
    ensure_surface: Callable[[int], Awaitable[None]], *, send_id: int
) -> None:
    """Supervised fire-and-forget — the manager's confirm never waits on the
    board-card POST (F2-29)."""
    task = asyncio.create_task(
        _attempt_surface(ensure_surface, send_id), name=f"lab-surface-{send_id}"
    )
    _SURFACE_TASKS.add(task)
    task.add_done_callback(_SURFACE_TASKS.discard)
    task.add_done_callback(_log_surface_task)


async def drain_pending_surface_tasks() -> None:
    """E2E teardown (testing.md §21)."""
    if _SURFACE_TASKS:
        await asyncio.gather(*_SURFACE_TASKS, return_exceptions=True)


class LabSendWatchmanService:
    """Re-attempts every send whose board card never landed; pages the error
    topic once per row past the 10-minute stale window (F2-01)."""

    __slots__ = ("_ensure_surface", "_pages", "_repo")

    def __init__(
        self,
        repo: LabRepository,
        ensure_surface: Callable[[int], Awaitable[None]],
    ) -> None:
        self._repo = repo
        self._ensure_surface = ensure_surface
        self._pages: dict[int, str] = {}

    def _page_row(
        self, key: int, event: str, *, reason: str, exc: bool = False, **fields: object
    ) -> None:
        # doctor_dispatch._page_row's exc contract: the FIRST page of a caught
        # exception carries the traceback (logger.exception), repeats stay INFO
        # with exc_info so the content is never reduced to a bare class name.
        if self._pages.get(key) == reason:
            logger.info(event, reason=reason, exc_info=exc or None, **fields)
            return
        self._pages[key] = reason
        if exc:
            logger.exception(event, reason=reason, **fields)
        else:
            logger.error(event, reason=reason, **fields)

    async def run_sweep_once(self) -> int:
        """Re-attempt every board-card-less send past the in-flight window;
        a row still stuck past `_STALE_AFTER` pages the error topic once
        (F2-01). Returns the count of sends whose board card posted."""
        logger.info("lab_send_surface_sweep_started")
        now = now_tashkent()
        rows = await self._repo.pending_surface_sends(now - _IN_FLIGHT_WINDOW)
        posted = 0
        for row in rows:
            try:
                await self._ensure_surface(row.id)
                after = await self._repo.get(row.id)
            except Exception as exc:
                # Sweep-item isolation, mirrors doctor_dispatch.py's per-row
                # catch: one row's failure must never abort the rest.
                self._page_row(
                    row.id,
                    "lab_send_surface_sweep_item_failed",
                    reason=type(exc).__name__,
                    error=str(exc),
                    exc=True,
                    send_id=row.id,
                )
                continue
            if after is not None and after.board_message_id is not None:
                posted += 1
                self._pages.pop(row.id, None)
            elif now - row.created_at > _STALE_AFTER:
                self._page_row(
                    row.id,
                    "lab_send_surface_stuck",
                    reason="stuck",
                    send_id=row.id,
                    pending_for_s=int((now - row.created_at).total_seconds()),
                )
        pending_ids = {r.id for r in rows}
        self._pages = {k: v for k, v in self._pages.items() if k in pending_ids}
        logger.info(
            "lab_send_surface_sweep_completed", posted=posted, pending=len(rows)
        )
        return posted
