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
from datetime import datetime, timedelta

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


_ANCHOR_TASKS: set[asyncio.Task[None]] = set()


async def _attempt_anchor(
    ensure_anchor: Callable[[int], Awaitable[None]], send_id: int
) -> None:
    try:
        await ensure_anchor(send_id)
    except _TRANSIENT as exc:
        # Attempt one never pages: the topic is already bound and usable, and
        # the sweep owns the escalation (the F2-29 surface contract, verbatim).
        logger.warning(
            "lab_topic_anchor_inline_attempt_failed", send_id=send_id, error=str(exc)
        )


def fire_topic_anchor(
    ensure_anchor: Callable[[int], Awaitable[None]], *, send_id: int
) -> None:
    """Supervised fire-and-forget — the 📂 press never waits on the anchor card
    (fix-3 §4.16); the topic it just bound is already usable."""
    task = asyncio.create_task(
        _attempt_anchor(ensure_anchor, send_id), name=f"lab-anchor-{send_id}"
    )
    _ANCHOR_TASKS.add(task)
    task.add_done_callback(_ANCHOR_TASKS.discard)
    task.add_done_callback(_log_surface_task)


async def drain_pending_anchor_tasks() -> None:
    """E2E teardown (testing.md §21) — await this loop's pending anchor tasks.

    Only tasks belonging to the RUNNING loop can be awaited, and this set is
    module-level, so it outlives any single loop: a test that opens a topic and
    never drains leaves its anchor task pending, its loop closes, and the next
    drain used to die on «attached to a different loop». That made the split
    across xdist workers decide whether the suite was green — four
    `test_board_service` cases failed together the moment T8 added a file
    (2026-08-06). A leftover from a dead loop is dropped, never awaited: its loop
    is gone, so there is nothing left to wait for.
    """
    loop = asyncio.get_running_loop()
    mine = [t for t in _ANCHOR_TASKS if t.get_loop() is loop]
    _ANCHOR_TASKS.intersection_update(mine)
    if mine:
        await asyncio.gather(*mine, return_exceptions=True)


class LabSendWatchmanService:
    """Re-attempts every send whose board card never landed; pages the error
    topic once per row past the 10-minute stale window (F2-01)."""

    __slots__ = (
        "_anchor_pages",
        "_ensure_anchor",
        "_ensure_surface",
        "_pages",
        "_repo",
    )

    def __init__(
        self,
        repo: LabRepository,
        ensure_surface: Callable[[int], Awaitable[None]],
        *,
        ensure_anchor: Callable[[int], Awaitable[None]] | None = None,
    ) -> None:
        self._repo = repo
        self._ensure_surface = ensure_surface
        # fix-3 §4.16: the second thing that can be missing — a bound topic
        # whose anchor card never landed. Optional so a container without the
        # board service still sweeps the board cards.
        self._ensure_anchor = ensure_anchor
        self._pages: dict[int, str] = {}
        self._anchor_pages: dict[int, str] = {}

    def _page_row(
        self,
        pages: dict[int, str],
        key: int,
        event: str,
        *,
        reason: str,
        exc: bool = False,
        **fields: object,
    ) -> None:
        # doctor_dispatch._page_row's exc contract: the FIRST page of a caught
        # exception carries the traceback (logger.exception), repeats stay INFO
        # with exc_info so the content is never reduced to a bare class name.
        # `pages` is the re-arm state of ONE sweep half (board card / anchor) —
        # a row can be pending in both without either muting the other.
        if pages.get(key) == reason:
            logger.info(event, reason=reason, exc_info=exc or None, **fields)
            return
        pages[key] = reason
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
                    self._pages,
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
                    self._pages,
                    row.id,
                    "lab_send_surface_stuck",
                    reason="stuck",
                    send_id=row.id,
                    pending_for_s=int((now - row.created_at).total_seconds()),
                )
        pending_ids = {r.id for r in rows}
        self._pages = {k: v for k, v in self._pages.items() if k in pending_ids}
        await self._sweep_anchors(now)
        logger.info(
            "lab_send_surface_sweep_completed", posted=posted, pending=len(rows)
        )
        return posted

    async def _sweep_anchors(self, now: datetime) -> None:
        """fix-3 §4.16: a topic bound by the press whose anchor card never
        landed. Same shape as the board-card half — re-attempt every row past
        the in-flight window, page ONCE per row past the stale window."""
        if self._ensure_anchor is None:
            return
        rows = await self._repo.pending_anchor_sends(now - _IN_FLIGHT_WINDOW)
        for row in rows:
            try:
                await self._ensure_anchor(row.id)
                snapshot = await self._repo.read_snapshot(row.id)
            except Exception as exc:
                self._page_row(
                    self._anchor_pages,
                    row.id,
                    "lab_topic_anchor_sweep_item_failed",
                    reason=type(exc).__name__,
                    error=str(exc),
                    exc=True,
                    send_id=row.id,
                )
                continue
            if snapshot.header_message_id is not None:
                self._anchor_pages.pop(row.id, None)
            elif now - row.created_at > _STALE_AFTER:
                self._page_row(
                    self._anchor_pages,
                    row.id,
                    "lab_topic_anchor_stuck",
                    reason="stuck",
                    send_id=row.id,
                    pending_for_s=int((now - row.created_at).total_seconds()),
                )
        pending_ids = {r.id for r in rows}
        self._anchor_pages = {
            k: v for k, v in self._anchor_pages.items() if k in pending_ids
        }
