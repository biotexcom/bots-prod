"""Central timed-job registry (composition root — may import any project).

The single place that knows every project's scheduled jobs. A future timed
feature = one more ScheduledJob here. NOT in libs/ (would force libs→call_bot).
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import asyncpg
import structlog
from aiogram import Bot
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI

from libs.core.timezone import TASHKENT, now_tashkent
from libs.scheduler.scheduler import ScheduledJob

if TYPE_CHECKING:
    from apps.lab.providers.dialog import LabDialogProcessManager
    from apps.lab.repositories.lab_repo import LabRepository
    from apps.lab.services.board_service import BoardService
    from libs.lab_link import CandidateLabSink
    from libs.topics.topic_service import OverdueTopic

logger = structlog.get_logger(__name__)

# An owner chat is swept once it has been idle this long since the last tracked
# activity — never wiped mid-conversation (§11.5).
_OWNER_IDLE = timedelta(minutes=60)


async def _run_lock_sweep_once(app: FastAPI) -> None:
    """One pass of the nightly обзвон-lock sweep (recompute every active trainee
    and repaint those sitting on the обзвон list)."""
    from apps.call_bot.repositories.redis_call_state import RedisCallState
    from apps.call_bot.repositories.redis_session import RedisTraineeSession
    from apps.call_bot.services.lock_sweep import make_obzvon_rerender, run_lock_sweep
    from libs.core.config import Settings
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


async def _run_owner_chat_sweep_once(app: FastAPI) -> None:
    """One pass of the owner-chat idle sweep (§11.5): for every active owner whose
    assistant chat has been idle ≥ 60 min, delete every tracked message EXCEPT the
    pinned ❓ Home and reset the visit. An active (<60 min) or empty chat is left
    alone; one owner's failure never aborts the batch."""
    from apps.call_bot.repositories.redis_session import RedisTraineeSession
    from apps.qa.repositories.redis_qa_session import RedisQASession
    from libs.models.enums import ManagerRole
    from libs.repositories.protocols import ManagerRoleReader
    from libs.telegram.delete_messages import delete_messages_chunked

    logger.info("owner_chat_sweep_started")
    container = app.state.dishka_container
    swept = 0
    async with container() as request:
        bot = await request.get(Bot)
        qa_session = await request.get(RedisQASession)
        trainee_session = await request.get(RedisTraineeSession)
        managers = await request.get(ManagerRoleReader)
        owners = await managers.get_active_by_role(ManagerRole.OWNER)
        now = now_tashkent()
        for owner in owners:
            tid = owner.telegram_id
            try:
                ids = await qa_session.get_msg_ids(tid)
                if not ids:
                    continue
                last = await qa_session.get_last_activity(tid)
                if last is not None and now - last < _OWNER_IDLE:
                    continue  # still in the conversation — never wipe mid-use
                main_id = await trainee_session.get_main_msg_id(tid)
                to_delete = [i for i in ids if i != main_id]
                if to_delete:
                    await delete_messages_chunked(bot, tid, to_delete)
                await qa_session.clear(tid)
                await qa_session.clear_activity(tid)
                swept += 1
                logger.info("owner_chat_swept", tid=tid, deleted=len(to_delete))
            except Exception:
                logger.exception("owner_chat_sweep_owner_failed", tid=tid)
    logger.info("owner_chat_sweep_completed", swept=swept)


async def _run_lab_topic_sweep_once(app: FastAPI) -> None:
    """One pass of the lab personal-topic sweep (LAB1 → lab-one §4.1: an OPEN
    round dies after 12 h of quiet; a CLOSED round after 5 h of quiet with the
    exchange finished, or unconditionally at the 48 h ceiling). Deletes every
    overdue + deletable topic via the libs TopicService and NULLs its DB thread
    through the `on_deleted` write-port so the next sweep cannot re-find it.
    Per-topic delete failures are isolated inside TopicService.sweep."""
    from apps.lab.providers.dialog import LabDialogProcessManager
    from apps.lab.repositories.lab_repo import LabRepository
    from apps.lab.services.board_service import BoardService
    from apps.lab.services.topic_sweep_source import (
        LabOverdueTopicSource,
        send_id_from_key,
    )
    from libs.flows.observer_proposals import ObserverProposalsRepo
    from libs.lab_link import CandidateLabSink
    from libs.topics.topic_service import TopicService

    logger.info("lab_topic_sweep_started")
    container = app.state.dishka_container
    deleted = 0
    async with container() as request:
        topics = await request.get(TopicService)
        repo = await request.get(LabRepository)
        board = await request.get(BoardService)
        source = await request.get(LabOverdueTopicSource)
        proposals = await request.get(ObserverProposalsRepo)
        manager = await request.get(LabDialogProcessManager)
        sink = await request.get(CandidateLabSink)

        async def on_deleted(item: OverdueTopic) -> None:
            # f7: a dead topic's undecided proposals expire with it (design
            # §4.8) — first, so a repaint failure never leaves them pending
            # forever (the retrying sweep re-runs this idempotently, count 0).
            expired = await proposals.expire_pending_for_topic(
                item.group_id, item.thread_id
            )
            if expired:
                logger.info(
                    "observer_proposal_expired",
                    count=expired,
                    group_id=item.group_id,
                    thread_id=item.thread_id,
                )
            # Repaint the board card 🟢 → 🔵 BEFORE NULLing the thread (F4): if the
            # repaint fails, mark_topic_swept never runs, the topic stays re-findable,
            # and the next sweep retries (delete_topic is idempotent-True on an
            # already-gone topic) — so a swept topic's green link never dangles.
            sid = send_id_from_key(item.key)
            if await repo.closing_event_at(sid) is None:
                # OPEN round — the shipped path: the Mavzu button goes blue and
                # the lazy rebuild-on-press (F2-32) stays reachable.
                await board.refresh_board_keyboard(sid, force_no_topic=True)
            else:
                await _close_lab_channel(
                    sid,
                    item,
                    board=board,
                    repo=repo,
                    manager=manager,
                    sink=sink,
                )
            await repo.mark_topic_swept(sid)

        deleted = await topics.sweep(source, now=now_tashkent(), on_deleted=on_deleted)
    logger.info("lab_topic_sweep_completed", deleted=deleted)


async def _close_lab_channel(
    send_id: int,
    item: OverdueTopic,
    *,
    board: BoardService,
    repo: LabRepository,
    manager: LabDialogProcessManager,
    sink: CandidateLabSink,
) -> None:
    """lab-one §4.3: a CLOSED round's topic is gone, so the WHOLE channel goes.

    Three effects, in order: the board card loses every button (no 🔵 recreate
    is ever painted for a closed round — §4.4 says a new dispatch, not a
    rebuild); the operator's Claude surface is closed so no stale session
    resumes; and the manager's side is told, which strips [Ответить] and kills
    the round's file links.

    The FSM state of the topic is deliberately NOT cleared here: the topic and
    every ✅ button in it are already deleted, so the state is unreachable, and
    it expires on the shipped 7-day RedisStorage TTL (`middleware.md` §16).
    Reaching the dispatcher's storage from a scheduled job would add an
    app.state dependency for no behavioural gain.
    """
    from libs.llm.capture.model import DialogOutcome
    from libs.llm.engine.claude_runner import leave_claude_surface

    await board.strip_board_keyboard(send_id)
    await leave_claude_surface(
        send_id,
        (manager,),
        operator_id=0,
        capture_outcome=DialogOutcome.CANCELLED,
    )
    send = await repo.get(send_id)
    if send is None or send.contact_id is None:
        return
    try:
        await sink.lab_channel_closed(contact_id=send.contact_id, send_id=send_id)
    except (
        asyncpg.PostgresError,
        asyncpg.InterfaceError,
        ConnectionError,
        TimeoutError,
    ):
        # Best-effort + LOUD, the `_report_accepted` contract: an INFRA failure
        # must never abort the sweep, and must never be silent either. A BUG
        # propagates (post-work: the old broad `except Exception` claimed this
        # contract while absorbing bugs the siblings deliberately surface).
        logger.exception(
            "lab_channel_closed_failed",
            send_id=send_id,
            thread_id=item.thread_id,
        )


async def _run_doctor_topic_sweep_once(app: FastAPI) -> None:
    """One pass of the 12 h-idle doctor personal-topic sweep (ф4 §4.12). Deletes
    every overdue topic and, via `on_deleted`, repaints the board 📂 button blue
    (force_no_topic) BEFORE NULLing the DB thread (C5, the lab F4 ordering)."""
    from apps.doctor.config import DoctorRegistry
    from apps.doctor.providers.operator import DoctorOperatorProcessManager
    from apps.doctor.repositories.case_repo import DoctorCaseRepository
    from apps.doctor.services.board_service import DoctorBoardService
    from apps.doctor.services.topic_sweep_source import (
        DoctorOverdueTopicSource,
        case_id_from_key,
    )
    from libs.flows.observer_proposals import ObserverProposalsRepo
    from libs.topics.topic_service import TopicService

    logger.info("doctor_topic_sweep_started")
    container = app.state.dishka_container
    deleted = 0
    async with container() as request:
        topics = await request.get(TopicService)
        board = await request.get(DoctorBoardService)
        case_repo = await request.get(DoctorCaseRepository)
        registry = await request.get(DoctorRegistry)
        manager = await request.get(DoctorOperatorProcessManager)
        proposals = await request.get(ObserverProposalsRepo)
        source = DoctorOverdueTopicSource(case_repo, registry)

        async def on_deleted(item: OverdueTopic) -> None:
            # f7: a dead topic's undecided proposals expire with it (§4.8).
            expired = await proposals.expire_pending_for_topic(
                item.group_id, item.thread_id
            )
            if expired:
                logger.info(
                    "observer_proposal_expired",
                    count=expired,
                    group_id=item.group_id,
                    thread_id=item.thread_id,
                )
            case_id = case_id_from_key(item.key)
            await board.refresh_board_keyboard(case_id, force_no_topic=True)
            await case_repo.mark_topic_swept(case_id)
            # ф5а grill №6: the doctor holds session memory now — a swept topic
            # must not leave a resumable interrogation behind (the next dialog
            # on the same case would resume a stale session).
            manager.stop_background(case_id)
            await manager.clear_memory(case_id)
            logger.info("doctor_topic_swept_memory_cleared", case_id=case_id)

        deleted = await topics.sweep(source, now=now_tashkent(), on_deleted=on_deleted)
    logger.info("doctor_topic_sweep_completed", deleted=deleted)


async def _run_doctor_dispatch_sweep_once(app: FastAPI) -> None:
    """One pass of the ф4 doctor-dispatch retry sweep: re-dispatch every collected
    girl that never reached a doctor (registry mis-seed / transient failure). No
    girl is ever lost — a row stuck > 1 h escalates to the error topic."""
    from apps.potential.services.doctor_dispatch import DoctorDispatchService

    container = app.state.dishka_container
    async with container() as request:
        service = await request.get(DoctorDispatchService)
        await service.run_sweep_once()


async def _run_lab_send_watchman_once(app: FastAPI) -> None:
    """One pass of the F2-29 lab-send surface retry sweep: a send whose board
    card never posted is retried; a row stuck > 10 min escalates once."""
    from apps.lab.services.lab_send_watchman import LabSendWatchmanService

    container = app.state.dishka_container
    async with container() as request:
        service = await request.get(LabSendWatchmanService)
        await service.run_sweep_once()


async def _run_lab_intake_poller_once(app: FastAPI) -> None:
    """One pass of the LAB2 intake retry poller (Claude-down files → re-run)."""
    from apps.lab.services.intake_queue_poller import run_intake_poller_once

    await run_intake_poller_once(app)


async def _run_lab_orphan_sweep_once(app: FastAPI) -> None:
    """One pass of the local-server orphan-file sweep (disk hygiene, all file
    types). The per-file `finally` already deletes each processed copy; this prunes
    orphans a crash or a dead-lettered row leaves behind so the capped work dir
    never fills."""
    from apps.lab.services.lab_orphan_sweep import run_orphan_sweep_once
    from libs.core.config import Settings

    container = app.state.dishka_container
    async with container() as request:
        settings = await request.get(Settings)
    if not settings.lab.bot_api_base_url:
        return  # no local server → no work dir to sweep
    await run_orphan_sweep_once(root=settings.lab.bot_api_work_dir)


async def _make_gcs_reconciler(app: FastAPI):  # type: ignore[no-untyped-def]
    from aiogram import Bot

    from libs.core.config import Settings
    from libs.files.reconcile import GcsReconciler
    from libs.files.repo import FilesRepository
    from libs.storage.blob import BlobStore

    container = app.state.dishka_container
    async with container() as request:
        bot = await request.get(Bot)
        blob = await request.get(BlobStore)
        repo = await request.get(FilesRepository)
        settings = await request.get(Settings)
    env = "test" if settings.debug else "prod"
    return GcsReconciler(bot=bot, blob=blob, repo=repo, env=env)


async def _run_gcs_reupload_once(app: FastAPI) -> None:
    """1d Task 20 (a): re-upload files rows whose GCS put failed (gs_uri NULL)
    — the true no-GCS read gap self-heals within the hour."""
    reconciler = await _make_gcs_reconciler(app)
    await reconciler.reupload_once()


async def _run_gcs_orphan_sweep_once(app: FastAPI) -> None:
    """1d Task 20 (b): nightly reap of GCS objects no files row points at
    (24h age + generation guard; deletes are free)."""
    reconciler = await _make_gcs_reconciler(app)
    await reconciler.sweep_orphans_once()


async def _run_observer_retry_once(app: FastAPI) -> None:
    """f8a §4.5 retry alarm (every minute): wake every FAILED-and-queued observer
    topic whose backoff has elapsed. Idempotent no-op when nothing is pending."""
    from libs.flows.topic_turns import TopicTurnConductor

    container = app.state.dishka_container
    async with container() as request:
        conductor = await request.get(TopicTurnConductor)
        await conductor.retry_pending()


async def _run_observer_watchman_once(app: FastAPI) -> None:
    """f8a §4.5 quiet-death watchman (every 30 min): page the error topic when
    the observer engine has queued work AND its heartbeat is ≥2 WORKING hours old
    — inside the clinic's 09:00–21:00 Tashkent day only (a night stall is not
    stale until the morning). A quiet-but-alive engine never pages."""
    from libs.flows.topic_turns import (
        WORKING_DAY,
        TopicTurnQueue,
        working_hours_elapsed,
    )

    container = app.state.dishka_container
    async with container() as request:
        queue = await request.get(TopicTurnQueue)
        pending = await queue.scan_pending()
        if not pending:
            return
        now = now_tashkent()
        if not (WORKING_DAY[0] <= now.hour < WORKING_DAY[1]):
            return  # outside the working day — a quiet night is expected
        hb = await queue.heartbeat_at()
    stalled = hb is None or working_hours_elapsed(hb, now) >= timedelta(hours=2)
    if stalled:
        logger.error(
            "observer_watchman_stalled",
            pending_topics=len(pending),
            heartbeat=hb.isoformat() if hb else None,
        )


def all_jobs(app: FastAPI) -> list[ScheduledJob]:
    return [
        ScheduledJob(
            id="obzvon-lock-sweep",
            func=_run_lock_sweep_once,
            trigger=CronTrigger(hour=0, minute=1, timezone=TASHKENT),
            args=(app,),
        ),
        ScheduledJob(
            id="owner-chat-sweep",
            func=_run_owner_chat_sweep_once,
            trigger=CronTrigger(minute="*/15", timezone=TASHKENT),
            args=(app,),
        ),
        ScheduledJob(
            id="lab-topic-sweep",
            func=_run_lab_topic_sweep_once,
            trigger=CronTrigger(minute="*/15", timezone=TASHKENT),
            args=(app,),
        ),
        ScheduledJob(
            id="doctor-dispatch-sweep",
            func=_run_doctor_dispatch_sweep_once,
            trigger=CronTrigger(minute="*/5", timezone=TASHKENT),
            args=(app,),
        ),
        ScheduledJob(
            id="doctor-topic-sweep",
            func=_run_doctor_topic_sweep_once,
            trigger=CronTrigger(minute="*/15", timezone=TASHKENT),
            args=(app,),
        ),
        ScheduledJob(
            id="lab-send-watchman",
            func=_run_lab_send_watchman_once,
            trigger=CronTrigger(minute="*/2", timezone=TASHKENT),
            args=(app,),
        ),
        ScheduledJob(
            id="lab-intake-poller",
            func=_run_lab_intake_poller_once,
            trigger=CronTrigger(minute="*", timezone=TASHKENT),
            args=(app,),
        ),
        ScheduledJob(
            id="lab-orphan-sweep",
            func=_run_lab_orphan_sweep_once,
            trigger=CronTrigger(minute="*/30", timezone=TASHKENT),
            args=(app,),
        ),
        ScheduledJob(
            id="gcs-reupload",
            func=_run_gcs_reupload_once,
            trigger=CronTrigger(minute=17, timezone=TASHKENT),
            args=(app,),
        ),
        ScheduledJob(
            id="gcs-orphan-sweep",
            func=_run_gcs_orphan_sweep_once,
            trigger=CronTrigger(hour=4, minute=17, timezone=TASHKENT),
            args=(app,),
        ),
        ScheduledJob(
            id="observer-retry-alarm",
            func=_run_observer_retry_once,
            trigger=CronTrigger(minute="*", timezone=TASHKENT),
            args=(app,),
        ),
        ScheduledJob(
            id="observer-watchman",
            func=_run_observer_watchman_once,
            trigger=CronTrigger(minute="*/30", timezone=TASHKENT),
            args=(app,),
        ),
    ]
