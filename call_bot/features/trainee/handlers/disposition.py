"""Disposition handler — on_disposition callback."""

from __future__ import annotations

from copy import replace

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_card import fire_and_forget_render
from call_bot.services.protocols import CardDataFetcher, DispositionApplier
from libs.config import Settings

logger = structlog.get_logger(__name__)


def create_disposition_router() -> Router:
    """Create disposition handler router."""
    router = Router(name="trainee_disposition")

    @router.callback_query(TraineeAction.filter(F.action == "disposition"))
    @inject
    async def on_disposition(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        disposition_service: FromDishka[DispositionApplier],
        card_fetcher: FromDishka[CardDataFetcher],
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

        patched_contact = replace(data.contact, disposition=disposition)
        fresh_data = replace(data, contact=patched_contact)

        fire_and_forget_render(
            callback.bot,
            telegram_id,
            fresh_data,
            webapp_url=settings.call.webapp_url,
        )

    return router
