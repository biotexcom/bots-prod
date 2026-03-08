"""Active poller registry — shared module-level storage for background poller tasks."""

import asyncio
import time
from typing import NamedTuple

import structlog

logger = structlog.get_logger(__name__)


class PollerInfo(NamedTuple):
    """Immutable record for a running poller task."""

    task: asyncio.Task[None]
    started_at: float
    phone: str
    telegram_id: int


_active_pollers: dict[int, PollerInfo] = {}
_task_to_contact: dict[asyncio.Task[None], int] = {}


def register_poller(
    *,
    contact_id: int,
    task: asyncio.Task[None],
    phone: str,
    telegram_id: int,
    started_at: float | None = None,
) -> None:
    """Register a poller task for monitoring. Overwrites if exists."""
    _active_pollers[contact_id] = PollerInfo(
        task=task,
        started_at=started_at if started_at is not None else time.monotonic(),
        phone=phone,
        telegram_id=telegram_id,
    )
    _task_to_contact[task] = contact_id


def unregister_poller(contact_id: int) -> None:
    """Remove poller from registry (called from done callback)."""
    info = _active_pollers.pop(contact_id, None)
    if info is not None:
        _task_to_contact.pop(info.task, None)


def cancel_poller(contact_id: int) -> bool:
    """Cancel active poller for contact. Returns True if cancelled."""
    info = _active_pollers.pop(contact_id, None)
    if info is not None:
        _task_to_contact.pop(info.task, None)
        if not info.task.done():
            info.task.cancel()
            logger.info("poller_cancelled", contact_id=contact_id)
            return True
    return False


def get_active_pollers() -> dict[int, PollerInfo]:
    """Return active pollers dict for monitoring."""
    return _active_pollers


def poller_done_callback(task: asyncio.Task[None]) -> None:
    """Done callback: unregister from registry + log exceptions."""
    cid = _task_to_contact.pop(task, None)
    if cid is not None:
        _active_pollers.pop(cid, None)
    if not task.cancelled() and (exc := task.exception()):
        logger.exception("poller_task_failed", exc_info=exc)
