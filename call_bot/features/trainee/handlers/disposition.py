"""Disposition handler — on_disposition callback."""

from copy import replace

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render import render_card
from call_bot.features.trainee.templates import ContactCardTemplates
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher, DispositionApplier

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
        session: FromDishka[RedisTraineeSession],
    ) -> None:
        """Handle disposition button click."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        assert callback_data.value is not None

        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id
        disposition = callback_data.value

        # 1. Fetch card data BEFORE applying (contact may be trashed)
        try:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except ContactNotFoundError:
            await callback.answer(
                ContactCardTemplates.contact_not_found(),
                show_alert=True,
            )
            return

        state = data.call_state

        # 2. Apply disposition (may trash the contact)
        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        logger.info(
            "disposition_selected",
            contact_id=contact_id,
            telegram_id=telegram_id,
            disposition=disposition,
        )

        # 3. Re-render card with disposition applied
        try:
            fresh_data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except ContactNotFoundError:
            # Contact was trashed — render from pre-fetch data with disposition patched
            patched_contact = replace(data.contact, disposition=disposition)
            fresh_data = replace(data, contact=patched_contact)

        await render_card(callback.bot, telegram_id, fresh_data, session)
        await callback.answer()

    return router
