"""Bot entry point — FastAPI + aiogram webhook."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from itertools import chain

import asyncpg
import structlog
from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from aiogram.utils.callback_answer import CallbackAnswerMiddleware
from dishka import AsyncContainer, make_async_container
from dishka.integrations.aiogram import setup_dishka as setup_dishka_aiogram
from dishka.integrations.fastapi import FastapiProvider, setup_dishka
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from redis.asyncio import Redis

from apps.ad_telegram.features import auto_discover as discover_ad_features
from apps.ad_telegram.providers import get_all_providers as get_ad_providers
from apps.call_bot.api.routes import router as unitalk_router
from apps.call_bot.api.routes.webapp import router as webapp_router
from apps.call_bot.api.routes.webapp.page import router as webapp_page_router
from apps.call_bot.features import auto_discover as discover_call_features
from apps.call_bot.providers import get_all_providers as get_call_providers
from apps.doctor.features import auto_discover as discover_doctor_features
from apps.doctor.providers import get_all_providers as get_doctor_providers
from apps.lab.features import auto_discover as discover_lab_features
from apps.lab.providers import get_all_providers as get_lab_providers
from apps.potential.features import auto_discover as discover_potential_features
from apps.potential.providers import get_all_providers as get_potential_providers
from apps.qa.features import auto_discover as discover_qa_features
from apps.qa.providers import get_all_providers as get_qa_providers
from db.migrate import run_migrations
from libs.api.routes import health
from libs.api.routes.files import router as files_router
from libs.api.routes.telegram import router as telegram_router
from libs.core.config import Settings, get_settings
from libs.core.logging_config import setup_logging
from libs.flows.topic_turns import TopicTurnConductor
from libs.llm.engine.claude_runner import drain_pending_streams
from libs.middleware import ContactResolver, get_global_middleware
from libs.middleware.dispatcher.throttle import ThrottleMiddleware
from libs.providers import get_libs_providers
from libs.scheduler.scheduler import create_scheduler, register
from libs.telegram.bot_info import setup_bot_info
from libs.telegram.telegram_error_handler import setup_telegram_error_handler
from libs.templates.bot_description import BotDescriptionTemplates as t
from scheduled_jobs import (
    _run_doctor_dispatch_sweep_once,
    all_jobs,
)

logger = structlog.get_logger(__name__)


def _build_open_contact_resolver(redis: Redis | None) -> ContactResolver | None:
    """Build the active-tab → open-contact resolver for BehaviourLogMiddleware.

    Takes the application's canonical `Redis` client (`decode_responses=True`,
    the same one the sessions are written with) — NOT the aiogram `RedisStorage`
    internal client, which is bytes-mode and would silently fail every session
    parse (str-keyed dicts / `frozenset[str]` tab validation). `None` (e.g.
    MemoryStorage unit tests) → no contact_id binding. Reads only existing
    session fields: obzvon `current_contact_id` / potential `opened_contact_id`,
    picked by the `active_tab` single-source-of-truth.
    """
    if redis is None:
        return None

    from apps.call_bot.repositories.redis_session import RedisTraineeSession
    from apps.potential.repositories.redis_potential_session import (
        RedisPotentialSession,
    )

    trainee_session = RedisTraineeSession(redis)
    potential_session = RedisPotentialSession(redis)

    async def resolve(telegram_id: int) -> int | None:
        # One HMGET covers the obzvon case (tab + current_contact_id together).
        (
            tab,
            current_contact_id,
        ) = await trainee_session.get_active_tab_and_current_contact(telegram_id)
        if tab == "obzvon":
            return current_contact_id
        if tab == "potential":
            state = await potential_session.get_ui_state(telegram_id)
            return state["opened_contact_id"]
        return None

    return resolve


def create_dp(
    storage: BaseStorage, *, open_contact_redis: Redis | None = None
) -> Dispatcher:
    """Build Dispatcher with global middleware + content filter (Phase S9).

    `open_contact_redis` is the canonical `decode_responses=True` client used to
    resolve the open contact for behavioural-capture attribution; `None` (unit
    tests / MemoryStorage) disables contact_id binding.

    `events_isolation` (architecture §7.0): prevents parallel handlers for the same
    FSM key. Critical for S3+ LLM flows and S1b+ multi-step transactions.

    `ContentFilterMiddleware` (Phase S9): single global instance attached to
    `dp.message.outer_middleware`. NOT `dp.update.outer_middleware` -- that level
    sees `event=Update`, not `Message`, so the middleware's
    `isinstance(event, Message)` guard would always pass through.
    `data["state"]: FSMContext` is still populated when our middleware runs
    because aiogram's built-in `FSMContextMiddleware` (registered on
    `dp.update.outer_middleware` in `Dispatcher.__init__`) fires before
    event-type dispatch reaches `dp.message`. `_lang_var` is set by our
    `LangMiddleware` (also on `dp.update.outer_middleware`) for the same reason.
    Features register their <state, rule> pairs via `content_mw.register()`
    during startup; the instance is stashed on `dp["content_filter_mw"]` so
    `register_all` can access it.

    Feature routers are NOT included here — they're discovered and attached in
    the lifespan AFTER `setup_dishka_aiogram` so @inject handlers resolve
    correctly.
    """
    from libs.middleware import ContentFilterMiddleware
    from libs.templates.content_filter import ContentFilterTemplates

    create_iso = getattr(storage, "create_isolation", None)
    isolation = create_iso() if create_iso else SimpleEventIsolation()

    dp = Dispatcher(
        storage=storage,
        # ф5а D1: CHAT_TOPIC — in a private chat chat_id == user_id, so every DM
        # surface keeps byte-identical storage keys; in a GROUP the dialog state
        # is deliberately topic-shared (the only group StatesGroup is
        # BrainDialogSG — many writers drive ONE dialog, §4.18-A3), and
        # events_isolation serializes handlers per TOPIC on the same key. A
        # future group surface needing per-user flows must build its own keyed
        # FSMContext instead of reverting this strategy.
        fsm_strategy=FSMStrategy.CHAT_TOPIC,
        events_isolation=isolation,
    )

    content_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons,
    )
    dp["content_filter_mw"] = content_mw

    resolve_open_contact = _build_open_contact_resolver(open_contact_redis)
    for mw in get_global_middleware(resolve_open_contact=resolve_open_contact):
        dp.update.outer_middleware(mw)
    dp.message.outer_middleware(content_mw)

    dp.callback_query.middleware(CallbackAnswerMiddleware(pre=True))
    dp.callback_query.middleware(ThrottleMiddleware())
    return dp


def _resolve_webhook_ip(settings: object) -> str | None:
    """Pin the webhook to a fixed IPv4 in prod; None elsewhere.

    Prod with TELEGRAM_WEBHOOK_IP set → that IP (Telegram talks straight to EC2,
    skipping DuckDNS resolution; TLS still validated by SNI hostname). Empty or
    missing → None → today's DNS behaviour (dev has no TELEGRAM_WEBHOOK_IP).
    `settings` is duck-typed on `.telegram_webhook_ip` for testability.
    """
    return getattr(settings, "telegram_webhook_ip", "") or None


async def _set_webhook_forever(
    bot: Bot,
    url: str,
    secret: str,
    *,
    ip: str | None = None,
    allowed_updates: list[str] | None = None,
) -> None:
    """Register the webhook, retrying with capped backoff until Telegram accepts.

    Telegram rejects setWebhook when it cannot resolve the webhook host (e.g. a
    transient DuckDNS outage). That must NOT crash startup — the bot comes up and
    this supervised background task keeps retrying until the webhook sticks. It is
    cancelled on shutdown. Every 5th failure escalates to ERROR so a *persistent*
    outage surfaces in the error topic, while a brief blip stays at WARNING.

    `ip` pins Telegram to a fixed IPv4 (bypasses DuckDNS resolution); carried on
    every retry so the loop never reverts to the DNS-dependent path.
    `allowed_updates` is carried for the same reason — a retry that omitted it
    would silently narrow the set back to Telegram's default and switch off
    every update type that is not in it (C9).
    """
    delay = 5.0
    attempt = 0
    while True:
        try:
            async with asyncio.timeout(30):
                await bot.set_webhook(
                    url,
                    secret_token=secret,
                    ip_address=ip,
                    allowed_updates=allowed_updates,
                )
        except asyncio.CancelledError:
            raise
        except (TimeoutError, TelegramAPIError, OSError):
            attempt += 1
            if attempt % 5 == 0:
                logger.error("telegram_webhook_still_failing", url=url, attempt=attempt)
            else:
                logger.warning(
                    "telegram_webhook_retry", url=url, attempt=attempt, retry_in=delay
                )
            await asyncio.sleep(delay)
            delay = min(delay * 2, 300.0)
        else:
            logger.info("telegram_webhook_set", url=url, attempt=attempt)
            return


def _on_webhook_task_done(task: asyncio.Task[None]) -> None:
    """Surface an unexpected webhook-task crash (supervised fire-and-forget)."""
    if not task.cancelled() and (exc := task.exception()) is not None:
        logger.error("telegram_webhook_task_failed", exc_info=exc)


async def _setup_webhook(
    app: FastAPI,
    bot: Bot,
    url: str,
    secret: str,
    *,
    ip: str | None = None,
    allowed_updates: list[str] | None = None,
) -> None:
    """Set the webhook, but never let a transient failure crash startup.

    Normal path: one quick attempt succeeds and the webhook is live before the app
    serves. Failure path (Telegram can't resolve the host yet, e.g. a DuckDNS
    outage): log and hand off to a supervised background task, then let startup
    continue so the app comes up ``healthy`` and self-heals when DNS recovers.

    `ip` pins Telegram to a fixed IPv4 (skips DuckDNS resolution); forwarded to
    the inline attempt AND the retry task.

    `allowed_updates` REPLACES Telegram's default set, which omits
    `message_reaction` and `chat_join_request` entirely — the two rooms need
    both. It is computed from the dispatcher's OWN registrations
    (`resolve_used_update_types`) rather than written by hand, so a new handler
    type is asked for the moment it exists and a retired one stops being asked
    for; `tests/test_allowed_updates_drift.py` is what keeps that true.
    """
    # Fix 3 (owner 2026-08-09): the watchdog job (`webhook-watchdog` in
    # scheduled_jobs) re-asserts exactly this registration every minute — a
    # cleared/foreign url is put back within 60s instead of silently parking
    # every update (2.5h of pending updates observed live).
    app.state.expected_webhook = (url, secret, ip, allowed_updates)
    try:
        async with asyncio.timeout(15):
            await bot.set_webhook(
                url,
                secret_token=secret,
                ip_address=ip,
                allowed_updates=allowed_updates,
            )
        logger.info("telegram_webhook_set", url=url, attempt=0, updates=allowed_updates)
    except (TimeoutError, TelegramAPIError, OSError):
        logger.warning("telegram_webhook_deferred", url=url)
        task = asyncio.create_task(
            _set_webhook_forever(
                bot, url, secret, ip=ip, allowed_updates=allowed_updates
            ),
            name="set-webhook-retry",
        )
        task.add_done_callback(_on_webhook_task_done)
        app.state.webhook_task = task


async def _boot_infra(container: AsyncContainer, settings: Settings) -> Bot:
    """Migrations → error handler → bot info. Returns the resolved Bot."""
    pool = await container.get(asyncpg.Pool)
    await run_migrations(pool)

    bot = await container.get(Bot)
    setup_telegram_error_handler(
        bot, settings.error_topic_group_id, settings.error_topic_id
    )
    await setup_bot_info(
        bot,
        name=t.bot_name(),
        description_ru=t.description_ru(),
        description_uz=t.description_uz(),
        short_description_ru=t.short_description_ru(),
        short_description_uz=t.short_description_uz(),
    )
    return bot


async def _boot_dispatcher(container: AsyncContainer, bot: Bot) -> Dispatcher:
    """Storage/Redis → create_dp → Dishka wiring. Returns the wired Dispatcher."""
    storage = await container.get(RedisStorage)
    open_contact_redis = await container.get(Redis)
    dp = create_dp(storage=storage, open_contact_redis=open_contact_redis)
    dp["dishka_container"] = container
    setup_dishka_aiogram(container=container, router=dp, auto_inject=True)
    return dp


async def _discover_and_include_features(
    dp: Dispatcher, container: AsyncContainer
) -> None:
    # Feature routers — resolved via async auto_discover. Must happen AFTER
    # setup_dishka_aiogram so @inject handlers resolve correctly. Sequential
    # discovery is deliberate: parallel TaskGroup shaves <50 ms off startup
    # but trades deterministic failure diagnostics (S4b skill.6 review).
    # Phase S9: pass the global ContentFilterMiddleware so features can
    # register their <state, ContentRule> pairs during startup.
    content_mw = dp["content_filter_mw"]
    # ad_telegram is the PUBLIC surface — discovered + included FIRST so its
    # NotManagerFilter gate pre-empts the manager `/start` for unknown users.
    ad_routers = await discover_ad_features(container, content_mw)
    call_routers = await discover_call_features(container, content_mw)
    potential_routers = await discover_potential_features(container, content_mw)
    qa_routers = await discover_qa_features(container, content_mw)
    lab_routers = await discover_lab_features(container, content_mw)
    doctor_routers = await discover_doctor_features(container, content_mw)
    logger.info(
        "features_discovered",
        ad=len(ad_routers),
        call=len(call_routers),
        potential=len(potential_routers),
        qa=len(qa_routers),
        lab=len(lab_routers),
        doctor=len(doctor_routers),
    )
    # qa BEFORE potential: the assistant is the UNIVERSAL surface (every
    # role uses it), so an owner's qa callbacks reach it before the
    # trainee-only potential router denies-and-swallows them (the owner is
    # not a trainee). ad stays first (public NotManager gate), call keeps
    # /start ownership.
    # lab is group-filtered (LabGroupFilter) to its own supergroup, so it
    # never collides with the private-DM surfaces; placed last.
    # doctor is group-filtered (DoctorGroupFilter) to its own supergroup(s),
    # like lab — never collides with DM surfaces; placed last.
    for r in chain(
        ad_routers,
        call_routers,
        qa_routers,
        potential_routers,
        lab_routers,
        doctor_routers,
    ):
        dp.include_router(r)


async def _post_startup_catchup(app: FastAPI, container: AsyncContainer) -> None:
    # T43 (queue §9a ii): the lab topic sweep is GONE — her topics accumulate.
    # A room somebody may still need to read is not rubbish, and the sweep was
    # deleting the conversation the two rooms exist to keep. The DOCTOR's sweep
    # and its own catch-up are untouched.

    # One-shot catch-up: dispatch collected girls who never reached a doctor
    # while the bot was down / before the registry was seeded (ф4).
    try:
        await _run_doctor_dispatch_sweep_once(app)
    except Exception:
        logger.exception("doctor_dispatch_sweep_startup_failed")

    # ф5а: buffered topic lines survive a restart in Redis — re-run their
    # batches now (timers died with the old process BY DESIGN, D2).
    try:
        conductor = await container.get(TopicTurnConductor)
        await conductor.flush_pending_on_startup()
    except Exception:
        logger.exception("topic_queue_flush_startup_failed")

    # Timed jobs (nightly Tashkent-midnight obzvon-lock sweep + any future
    # ScheduledJob in scheduled_jobs.all_jobs). Started AFTER emit_startup so
    # the container + bot + routers are ready when a job opens a request scope.
    scheduler = create_scheduler()
    register(scheduler, all_jobs(app))
    scheduler.start()
    app.state.scheduler = scheduler


async def _shutdown(
    app: FastAPI, bot: Bot, dp: Dispatcher, container: AsyncContainer
) -> None:
    # Each step in own try/except to ensure all run.
    try:
        await dp.emit_shutdown(bot=bot, dispatcher=dp)
    except Exception:
        logger.exception("shutdown_error", step="emit_shutdown")
    webhook_task = getattr(app.state, "webhook_task", None)
    if webhook_task is not None and not webhook_task.done():
        webhook_task.cancel()
        try:
            await webhook_task
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.exception("shutdown_error", step="webhook_task_cancel")
    scheduler = getattr(app.state, "scheduler", None)
    if scheduler is not None:
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            logger.exception("shutdown_error", step="scheduler_shutdown")
    # Fix 3 (owner 2026-08-09): the webhook is deliberately NOT deleted on
    # shutdown. The registration persists on Telegram's side and updates queue
    # server-side while the app is down; deleteWebhook is only needed to switch
    # to long polling, which this app never does. Deleting it here is what let a
    # DYING dev process erase the LIVE bot's registration (2.5h of updates sat
    # pending on 2026-08-09) — the next boot re-asserts it via `_setup_webhook`,
    # and the minute watchdog (`webhook_watchdog` in scheduled jobs) re-asserts
    # it mid-flight.
    try:
        await bot.session.close()
    except Exception:
        logger.exception("shutdown_error", step="bot_session_close")
    # ф3 carry-in 2: await in-flight fire-and-forget capture streams so they enqueue
    # their final writes BEFORE the container teardown's recorder drain flushes them
    # and the pool closes (else the last turns are lost). This is self-contained and
    # exception-safe (gather(return_exceptions=True)), so it needs no wrapper.
    await drain_pending_streams()
    try:
        await container.close()
    except Exception:
        logger.exception("shutdown_error", step="container_close")
    logger.info("app_stopped")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup: migrations, bot info, Dispatcher, webhook. Shutdown: cleanup."""
    loop = asyncio.get_running_loop()
    loop.set_task_factory(asyncio.eager_task_factory)
    logger.info("app_starting")

    settings = app.state.settings
    container = app.state.dishka_container

    try:
        bot = await _boot_infra(container, settings)
        dp = await _boot_dispatcher(container, bot)
        await _discover_and_include_features(dp, container)
        app.state.dp = dp
        app.state.bot = bot

        if settings.debug:
            from libs.dev.redis_hooks import register_redis_hook_globally

            storage = await container.get(RedisStorage)
            register_redis_hook_globally(dp, storage)

        webhook_url = f"https://{settings.domain}/webhook/telegram"
        webhook_ip = _resolve_webhook_ip(settings)
        await _setup_webhook(
            app,
            bot,
            webhook_url,
            settings.telegram_webhook_secret,
            ip=webhook_ip,
            # C9: computed AFTER feature discovery above, so the list is exactly
            # what the registered routers actually handle.
            allowed_updates=sorted(dp.resolve_used_update_types()),
        )

        await dp.emit_startup(bot=bot, dispatcher=dp)
        await _post_startup_catchup(app, container)
    except Exception:
        logger.exception("startup_failed")
        try:
            await container.close()
        except Exception:
            logger.exception("startup_cleanup_failed")
        raise

    yield

    await _shutdown(app, bot, dp, container)


def create_app() -> FastAPI:
    """App factory for ``uvicorn main:create_app --factory``."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.settings = settings

    # Routes
    app.include_router(health.router)
    app.include_router(telegram_router)
    app.include_router(files_router)
    app.include_router(unitalk_router)
    app.include_router(webapp_router)
    app.include_router(webapp_page_router)
    app.mount("/webapp", StaticFiles(directory="webapp", html=True), name="webapp")

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        # Webhook endpoints: return 200 to prevent sender retries on permanent errors
        if request.url.path.startswith("/webhook/"):
            logger.error("webhook_validation_error", body=exc.body, errors=exc.errors())
            return JSONResponse(status_code=200, content={"ok": True})
        # Non-webhook endpoints: standard 422 with validation details
        return JSONResponse(status_code=422, content={"detail": exc.errors()})

    # Full Dishka container — all providers (including potential S1b+)
    container = make_async_container(
        *get_libs_providers(),
        *get_ad_providers(),
        *get_call_providers(),
        *get_lab_providers(),
        *get_doctor_providers(),
        *get_potential_providers(),
        *get_qa_providers(),
        FastapiProvider(),
    )
    setup_dishka(container, app)

    return app
