"""Disposition handler — on_disposition callback."""

from __future__ import annotations

import asyncio
from copy import replace

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError, NoEmailError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_card import fire_and_forget_render
from call_bot.models.contact_phone import primary_phone
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import (
    CardDataFetcher,
    DispositionApplier,
    DispositionReporter,
)
from libs.common.schedule_delete import schedule_delete
from libs.config import Settings

logger = structlog.get_logger(__name__)

_pending_reports: set[asyncio.Task[None]] = set()


def _on_report_done(task: asyncio.Task[None]) -> None:
    """Remove task from pending set and log errors."""
    _pending_reports.discard(task)
    if task.cancelled():
        return
    exc = task.exception()
    if exc is None:
        return
    if isinstance(exc, NoEmailError):
        logger.error("sheets_no_email", task_name=task.get_name())
    else:
        logger.error(
            "background_report_failed",
            task_name=task.get_name(),
            exc_info=exc,
        )


def create_disposition_router() -> Router:
    """Create disposition handler router."""
    router = Router(name="trainee_disposition")

    @router.callback_query(TraineeAction.filter(F.action == "disposition"))
    @inject
    async def on_disposition(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        disposition_service: FromDishka[DispositionApplier],
        sheets_reporter: FromDishka[DispositionReporter],
        card_fetcher: FromDishka[CardDataFetcher],
        trainee_session: FromDishka[RedisTraineeSession],
        settings: FromDishka[Settings],
    ) -> None:
        """Handle disposition button click."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        assert callback_data.value is not None

        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id
        disposition = callback_data.value

        _not_found = False
        try:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except* ContactNotFoundError:
            _not_found = True
        if _not_found:
            return

        state = data.call_state

        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        bot = callback.bot

        async def _notify(text: str) -> None:
            assert bot is not None
            msg = await bot.send_message(telegram_id, text)
            schedule_delete(bot, telegram_id, [msg.message_id], delay=3.0)

        task = asyncio.create_task(
            sheets_reporter.report(
                telegram_id=telegram_id,
                contact=data.contact,
                call_state=data.call_state,
                disposition=disposition,
                primary_phone=primary_phone(data.phones),
                notify=_notify,
            ),
            name=f"report-{telegram_id}",
        )
        _pending_reports.add(task)
        task.add_done_callback(_on_report_done)

        patched_contact = replace(data.contact, disposition=disposition)
        fresh_data = replace(data, contact=patched_contact)

        fire_and_forget_render(
            callback.bot,
            telegram_id,
            fresh_data,
            trainee_session,
            webapp_url=settings.call.webapp_url,
        )

    return router
