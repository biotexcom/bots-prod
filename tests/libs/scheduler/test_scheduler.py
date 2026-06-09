"""Project-agnostic APScheduler engine: tz, job options, error listener."""

from __future__ import annotations

from apscheduler.triggers.cron import CronTrigger
from structlog.testing import capture_logs

from libs.common.timezone import TASHKENT
from libs.scheduler.scheduler import (
    ScheduledJob,
    _log_job_error,
    create_scheduler,
    register,
)


async def _noop() -> None: ...


def test_create_scheduler_uses_tashkent_tz() -> None:
    sched = create_scheduler()
    assert sched.timezone == TASHKENT


def test_register_adds_each_job_with_its_options() -> None:
    sched = create_scheduler()
    register(
        sched,
        [
            ScheduledJob(
                id="job-x",
                func=_noop,
                trigger=CronTrigger(hour=0, minute=1, timezone=TASHKENT),
            )
        ],
    )
    job = sched.get_job("job-x")
    assert job is not None
    assert job.max_instances == 1
    assert job.coalesce is True
    # 3600s grace = a midnight sweep that wakes late (busy server at 00:01) still
    # runs instead of being silently skipped — the whole reason for the engine.
    assert job.misfire_grace_time == 3600


def test_job_error_listener_logs_scheduled_job_failed() -> None:
    class _Evt:
        job_id = "job-x"
        exception = ValueError("boom")

    with capture_logs() as logs:
        _log_job_error(_Evt())
    assert any(
        e["event"] == "scheduled_job_failed" and e["job_id"] == "job-x" for e in logs
    )
