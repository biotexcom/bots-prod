"""Project-agnostic APScheduler engine (no feature-project imports).

In-process AsyncIOScheduler, memory jobstore, Tashkent timezone. A job that
raises is surfaced via an EVENT_JOB_ERROR listener (APScheduler swallows job
exceptions by default) → error topic. The schedule registry lives at the repo
root (`scheduled_jobs.py`), the composition root that may import any project.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field

import structlog
from apscheduler.events import EVENT_JOB_ERROR, JobExecutionEvent
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from libs.common.timezone import TASHKENT

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ScheduledJob:
    id: str
    func: Callable[..., Awaitable[None]]
    trigger: CronTrigger
    args: tuple[object, ...] = field(default_factory=tuple)
    misfire_grace_time: int = 3600
    coalesce: bool = True
    max_instances: int = 1


def _log_job_error(event: JobExecutionEvent) -> None:
    logger.error(
        "scheduled_job_failed", job_id=event.job_id, exc_info=event.exception
    )


def create_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=TASHKENT)
    scheduler.add_listener(_log_job_error, EVENT_JOB_ERROR)
    return scheduler


def register(scheduler: AsyncIOScheduler, jobs: Iterable[ScheduledJob]) -> None:
    for j in jobs:
        scheduler.add_job(
            j.func,
            trigger=j.trigger,
            args=j.args,
            id=j.id,
            misfire_grace_time=j.misfire_grace_time,
            coalesce=j.coalesce,
            max_instances=j.max_instances,
        )
