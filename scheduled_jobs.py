"""Central timed-job registry (composition root — may import any project).

The single place that knows every project's scheduled jobs. A future timed
feature = one more ScheduledJob here. NOT in libs/ (would force libs→call_bot).
"""

from __future__ import annotations

from aiogram import Bot
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI

from libs.common.timezone import TASHKENT
from libs.scheduler.scheduler import ScheduledJob


async def _run_lock_sweep_once(app: FastAPI) -> None:
    """One pass of the nightly обзвон-lock sweep (recompute every active trainee
    and repaint those sitting on the обзвон list)."""
    from call_bot.repositories.redis_call_state import RedisCallState
    from call_bot.repositories.redis_session import RedisTraineeSession
    from call_bot.services.lock_sweep import make_obzvon_rerender, run_lock_sweep
    from libs.config import Settings
    from libs.models.enums import ManagerRole
    from libs.repositories.protocols import ManagerRoleReader, ObzvonGateReader

    container = app.state.dishka_container
    async with container() as request:
        gate = await request.get(ObzvonGateReader)
        managers = await request.get(ManagerRoleReader)
        bot = await request.get(Bot)
        session = await request.get(RedisTraineeSession)
        call_state = await request.get(RedisCallState)
        settings = await request.get(Settings)

        trainees = await managers.get_active_by_role(ManagerRole.TRAINEE)
        ids = [m.telegram_id for m in trainees]
        rerender = make_obzvon_rerender(
            bot=bot, session=session, call_state=call_state, settings=settings
        )
        await run_lock_sweep(trainee_ids=ids, gate=gate, rerender=rerender)


def all_jobs(app: FastAPI) -> list[ScheduledJob]:
    return [
        ScheduledJob(
            id="obzvon-lock-sweep",
            func=_run_lock_sweep_once,
            trigger=CronTrigger(hour=0, minute=1, timezone=TASHKENT),
            args=(app,),
        ),
    ]
