"""Shared API entry point — FastAPI app factory.

Run: uvicorn api_main:create_app --factory --host 0.0.0.0 --port 8080
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import asyncpg
import structlog
from aiogram import Bot as _Bot
from dishka import make_async_container
from dishka.integrations.fastapi import FastapiProvider, setup_dishka
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from call_bot.api.routes import router as unitalk_router
from call_bot.api.routes.webapp import router as webapp_router
from call_bot.providers.call_state import CallStateProvider
from call_bot.providers.contact import ContactProvider
from call_bot.providers.contact_form import ContactFormProvider
from call_bot.providers.contact_phone import ContactPhoneProvider
from call_bot.providers.trainee_card import TraineeCardProvider
from call_bot.providers.trainee_session import TraineeSessionProvider
from db.migrate import run_migrations
from libs.api.routes import health
from libs.common.telegram_error_handler import setup_telegram_error_handler
from libs.config import get_settings
from libs.logging_config import setup_logging
from libs.providers import get_libs_providers

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("api_starting")
    settings = app.state.settings

    container = app.state.dishka_container
    try:
        pool = await container.get(asyncpg.Pool)
        await run_migrations(pool)

        bot = await container.get(_Bot)
        setup_telegram_error_handler(
            bot,
            settings.error_topic_group_id,
            settings.error_topic_id,
        )

        if settings.debug and settings.call.ngrok_auth_token:
            from call_bot.ngrok_tunnel import start_tunnel

            start_tunnel(
                port=settings.call.webhook_port,
                auth_token=settings.call.ngrok_auth_token,
                domain=settings.call.ngrok_domain,
            )
    except Exception:
        logger.exception("api_startup_failed")
        await container.close()
        raise

    yield

    if settings.debug and settings.call.ngrok_auth_token:
        from call_bot.ngrok_tunnel import stop_tunnel

        stop_tunnel()

    await container.close()
    logger.info("api_stopped")


def create_app() -> FastAPI:
    """App factory for ``uvicorn api_main:create_app --factory``."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.settings = settings

    # Shared routes
    app.include_router(health.router)

    # Call-bot domain routes
    app.include_router(unitalk_router)

    # Webapp API routes (Mini App)
    app.include_router(webapp_router)

    # Static files for Mini App (HTML/CSS/JS)
    app.mount("/webapp", StaticFiles(directory="webapp", html=True), name="webapp")

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        logger.error("webhook_validation_error", body=exc.body, errors=exc.errors())
        return JSONResponse(status_code=200, content={"ok": True})

    container = make_async_container(
        *get_libs_providers(),
        CallStateProvider(),
        TraineeSessionProvider(),
        ContactProvider(),
        TraineeCardProvider(),
        ContactPhoneProvider(),
        ContactFormProvider(),
        FastapiProvider(),
    )
    setup_dishka(container, app)

    return app
