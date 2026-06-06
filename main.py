"""Bot entry point — FastAPI + aiogram webhook."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, time, timedelta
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
from dishka import make_async_container
from dishka.integrations.aiogram import setup_dishka as setup_dishka_aiogram
from dishka.integrations.fastapi import FastapiProvider, setup_dishka
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from redis.asyncio import Redis

from ad_telegram.features import auto_discover as discover_ad_features
from ad_telegram.providers import get_all_providers as get_ad_providers
from call_bot.api.routes import router as unitalk_router
from call_bot.api.routes.webapp import router as webapp_router
from call_bot.api.routes.webapp.page import router as webapp_page_router
from call_bot.features import auto_discover as discover_call_features
from call_bot.providers import get_all_providers as get_call_providers
from db.migrate import run_migrations
from libs.api.routes import health
from libs.api.routes.telegram import router as telegram_router
from libs.bot_info import setup_bot_info
from libs.common.telegram_error_handler import setup_telegram_error_handler
from libs.common.timezone import now_tashkent
from libs.config import get_settings
from libs.logging_config import setup_logging
from libs.middleware import ContactResolver, get_global_middleware
from libs.middleware.dispatcher.throttle import ThrottleMiddleware
from libs.providers import get_libs_providers
from libs.templates.bot_description import BotDescriptionTemplates as t
from potential.features import auto_discover as discover_potential_features
from potential.providers import get_all_providers as get_potential_providers
from qa.features import auto_discover as discover_qa_features
from qa.providers import get_all_providers as get_qa_providers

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

    from call_bot.repositories.redis_session import RedisTraineeSession
    from potential.repositories.redis_potential_session import RedisPotentialSession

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
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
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


def _resolve_webhook_ip(settings: object, *, use_ngrok: bool) -> str | None:
    """Pin the webhook to a fixed IPv4 in prod; never in dev (ngrok).

    Prod with TELEGRAM_WEBHOOK_IP set → that IP (Telegram talks straight to EC2,
    skipping DuckDNS resolution; TLS still validated by SNI hostname). Empty →
    None → today's DNS behaviour. Dev/ngrok → always None (the pin never applies
    in dev). `settings` is duck-typed on `.telegram_webhook_ip` for testability.
    """
    if use_ngrok:
        return None
    return getattr(settings, "telegram_webhook_ip", "") or None


async def _set_webhook_forever(
    bot: Bot, url: str, secret: str, *, ip: str | None = None
) -> None:
    """Register the webhook, retrying with capped backoff until Telegram accepts.

    Telegram rejects setWebhook when it cannot resolve the webhook host (e.g. a
    transient DuckDNS outage). That must NOT crash startup — the bot comes up and
    this supervised background task keeps retrying until the webhook sticks. It is
    cancelled on shutdown. Every 5th failure escalates to ERROR so a *persistent*
    outage surfaces in the error topic, while a brief blip stays at WARNING.

    `ip` pins Telegram to a fixed IPv4 (bypasses DuckDNS resolution); carried on
    every retry so the loop never reverts to the DNS-dependent path.
    """
    delay = 5.0
    attempt = 0
    while True:
        try:
            async with asyncio.timeout(30):
                await bot.set_webhook(url, secret_token=secret, ip_address=ip)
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


def _seconds_until_tashkent_midnight() -> float:
    """Seconds from now until the next 00:00 in Asia/Tashkent."""
    now = now_tashkent()
    next_midnight = datetime.combine(
        now.date() + timedelta(days=1), time.min, tzinfo=now.tzinfo
    )
    return (next_midnight - now).total_seconds()


async def _run_lock_sweep_once(app: FastAPI) -> None:
    """One pass of the nightly obzvon-lock sweep: recompute every active trainee
    and re-render the obzvon list of those sitting on it (so a roster that went
    overdue at midnight turns red on its own)."""
    from call_bot.features.trainee.render_batch import render_batch_list
    from call_bot.repositories.redis_call_state import RedisCallState
    from call_bot.repositories.redis_session import RedisTraineeSession
    from call_bot.services.lock_sweep import run_lock_sweep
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

        async def rerender(tid: int, locked: bool) -> None:
            # No-op unless the trainee is sitting on the obzvon LIST (not a card)
            # with a live main message — otherwise the nightly edit is pointless
            # and would clobber a card / another tab.
            main_msg_id = await session.get_main_msg_id(tid)
            if main_msg_id is None:
                return
            if await session.get_active_tab(tid) != "obzvon":
                return
            if await session.get_current_contact_id(tid) is not None:
                return
            batch = await session.get_batch(tid) or []
            states = await call_state.get_batch_states(tid, batch) if batch else {}
            fresh = await session.get_batch_ad_fresh(tid)
            await render_batch_list(
                bot,
                tid,
                batch,
                states,
                main_msg_id,
                webapp_url=settings.call.webapp_url,
                fresh_ad_ids=frozenset(fresh),
                locked=locked,
            )

        await run_lock_sweep(trainee_ids=ids, gate=gate, rerender=rerender)


async def _lock_sweep_forever(app: FastAPI) -> None:
    """Supervised loop: at every Tashkent midnight recompute + re-render all
    trainees' obzvon locks. Mirrors _set_webhook_forever; cancelled on shutdown."""
    while True:
        try:
            await asyncio.sleep(_seconds_until_tashkent_midnight())
            await _run_lock_sweep_once(app)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("obzvon_lock_sweep_loop_error")
            await asyncio.sleep(60)  # avoid a hot crash loop


def _on_sweep_task_done(task: asyncio.Task[None]) -> None:
    """Surface an unexpected sweep-task crash (supervised fire-and-forget)."""
    if not task.cancelled() and (exc := task.exception()) is not None:
        logger.error("obzvon_lock_sweep_task_failed", exc_info=exc)


async def _setup_webhook(
    app: FastAPI, bot: Bot, url: str, secret: str, *, ip: str | None = None
) -> None:
    """Set the webhook, but never let a transient failure crash startup.

    Normal path: one quick attempt succeeds and the webhook is live before the app
    serves. Failure path (Telegram can't resolve the host yet, e.g. a DuckDNS
    outage): log and hand off to a supervised background task, then let startup
    continue so the app comes up ``healthy`` and self-heals when DNS recovers.

    `ip` pins Telegram to a fixed IPv4 (skips DuckDNS resolution); forwarded to
    the inline attempt AND the retry task.
    """
    try:
        async with asyncio.timeout(15):
            await bot.set_webhook(url, secret_token=secret, ip_address=ip)
        logger.info("telegram_webhook_set", url=url, attempt=0)
    except (TimeoutError, TelegramAPIError, OSError):
        logger.warning("telegram_webhook_deferred", url=url)
        task = asyncio.create_task(
            _set_webhook_forever(bot, url, secret, ip=ip), name="set-webhook-retry"
        )
        task.add_done_callback(_on_webhook_task_done)
        app.state.webhook_task = task


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup: migrations, bot info, Dispatcher, webhook. Shutdown: cleanup."""
    loop = asyncio.get_running_loop()
    loop.set_task_factory(asyncio.eager_task_factory)
    logger.info("app_starting")

    settings = app.state.settings
    container = app.state.dishka_container

    try:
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

        storage = await container.get(RedisStorage)
        open_contact_redis = await container.get(Redis)
        dp = create_dp(storage=storage, open_contact_redis=open_contact_redis)
        dp["dishka_container"] = container
        setup_dishka_aiogram(container=container, router=dp, auto_inject=True)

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
        logger.info(
            "features_discovered",
            ad=len(ad_routers),
            call=len(call_routers),
            potential=len(potential_routers),
            qa=len(qa_routers),
        )
        for r in chain(ad_routers, call_routers, potential_routers, qa_routers):
            dp.include_router(r)

        app.state.dp = dp
        app.state.bot = bot

        if settings.debug:
            from libs.dev.redis_hooks import register_redis_hook_globally

            register_redis_hook_globally(dp, storage)

        if settings.debug and settings.call.ngrok_auth_token:
            from call_bot.ngrok_tunnel import start_tunnel

            await asyncio.to_thread(
                start_tunnel,
                port=settings.call.webhook_port,
                auth_token=settings.call.ngrok_auth_token,
                domain=settings.call.ngrok_domain,
            )

        # In dev: use ngrok domain for webhook URL (Telegram rejects localhost)
        # In prod: use settings.domain (e.g. bots-prod.duckdns.org)
        use_ngrok = settings.debug and settings.call.ngrok_domain
        domain = settings.call.ngrok_domain if use_ngrok else settings.domain
        webhook_url = f"https://{domain}/webhook/telegram"
        webhook_ip = _resolve_webhook_ip(settings, use_ngrok=bool(use_ngrok))
        await _setup_webhook(
            app, bot, webhook_url, settings.telegram_webhook_secret, ip=webhook_ip
        )

        await dp.emit_startup(bot=bot, dispatcher=dp)

        # Nightly Tashkent-midnight obzvon-lock sweep (supervised; see
        # _lock_sweep_forever). Cancelled in shutdown.
        app.state.lock_sweep_task = asyncio.create_task(
            _lock_sweep_forever(app), name="obzvon-lock-sweep"
        )
        app.state.lock_sweep_task.add_done_callback(_on_sweep_task_done)
    except Exception:
        logger.exception("startup_failed")
        try:
            await container.close()
        except Exception:
            logger.exception("startup_cleanup_failed")
        raise

    yield

    # Shutdown — each step in own try/except to ensure all run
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
    sweep_task = getattr(app.state, "lock_sweep_task", None)
    if sweep_task is not None and not sweep_task.done():
        sweep_task.cancel()
        try:
            await sweep_task
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.exception("shutdown_error", step="lock_sweep_task_cancel")
    try:
        async with asyncio.timeout(10):
            await bot.delete_webhook()
    except Exception:
        logger.exception("shutdown_error", step="delete_webhook")
    try:
        await bot.session.close()
    except Exception:
        logger.exception("shutdown_error", step="bot_session_close")
    if settings.debug and settings.call.ngrok_auth_token:
        try:
            from call_bot.ngrok_tunnel import stop_tunnel

            await asyncio.to_thread(stop_tunnel)
        except Exception:
            logger.exception("shutdown_error", step="stop_tunnel")
    try:
        await container.close()
    except Exception:
        logger.exception("shutdown_error", step="container_close")
    logger.info("app_stopped")


def create_app() -> FastAPI:
    """App factory for ``uvicorn main:create_app --factory``."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.settings = settings

    # Routes
    app.include_router(health.router)
    app.include_router(telegram_router)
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
        *get_potential_providers(),
        *get_qa_providers(),
        FastapiProvider(),
    )
    setup_dishka(container, app)

    return app
