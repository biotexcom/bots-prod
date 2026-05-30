"""Bot entry point — FastAPI + aiogram webhook."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from itertools import chain

import asyncpg
import structlog
from aiogram import Bot, Dispatcher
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
from libs.config import get_settings
from libs.logging_config import setup_logging
from libs.middleware import get_global_middleware
from libs.middleware.dispatcher.throttle import ThrottleMiddleware
from libs.providers import get_libs_providers
from libs.templates.bot_description import BotDescriptionTemplates as t
from potential.features import auto_discover as discover_potential_features
from potential.providers import get_all_providers as get_potential_providers
from qa.features import auto_discover as discover_qa_features
from qa.providers import get_all_providers as get_qa_providers

logger = structlog.get_logger(__name__)


def create_dp(storage: BaseStorage) -> Dispatcher:
    """Build Dispatcher with global middleware + content filter (Phase S9).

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
        default_msg=ContentFilterTemplates.use_menu_buttons(),
    )
    dp["content_filter_mw"] = content_mw

    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    dp.message.outer_middleware(content_mw)

    dp.callback_query.middleware(CallbackAnswerMiddleware(pre=True))
    dp.callback_query.middleware(ThrottleMiddleware())
    return dp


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
        dp = create_dp(storage=storage)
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
        async with asyncio.timeout(30):
            await bot.set_webhook(
                webhook_url,
                secret_token=settings.telegram_webhook_secret,
            )
        logger.info("telegram_webhook_set", url=webhook_url)

        await dp.emit_startup(bot=bot, dispatcher=dp)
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
