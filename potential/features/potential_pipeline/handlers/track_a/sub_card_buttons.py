"""Single-event sub-card handlers: WAITING_BACK, COKE_BACK, COKE_FINISH."""

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.services.protocols import CardFetcher, CokeFinisher

logger = structlog.get_logger(__name__)


async def handle_back_to_main(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
    log_event: str,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id
    data = await state.get_data()
    contact_id_raw = data.get("contact_id")
    if contact_id_raw is None:
        logger.warning("track_a_back_no_contact_id", telegram_id=telegram_id)
        return
    contact_id = int(contact_id_raw)
    msg_id = callback.message.message_id
    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    fire_and_forget_card_render(
        callback.bot,
        telegram_id,
        card,
        msg_id=msg_id,
    )
    logger.info(log_event, telegram_id=telegram_id, contact_id=contact_id)


async def handle_finish_coke(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
    finisher: CokeFinisher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id
    data = await state.get_data()
    contact_id_raw = data.get("contact_id")
    if contact_id_raw is None:
        logger.warning("finish_coke_no_contact_id", telegram_id=telegram_id)
        return
    contact_id = int(contact_id_raw)
    msg_id = callback.message.message_id

    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    prev = card.track_a.coke_event_id
    if prev is None:
        logger.warning(
            "finish_coke_no_active_coke",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return
    await finisher.finish_coke(
        contact_id=contact_id,
        telegram_id=telegram_id,
        previous_event_id=prev,
    )
    card2 = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    fire_and_forget_card_render(
        callback.bot,
        telegram_id,
        card2,
        msg_id=msg_id,
    )


def create_period_sub_card_router() -> Router:
    router = Router(name="potential_pipeline_track_a_sub_buttons")

    @router.callback_query(PeriodSub.filter(F.action == PeriodSubAction.WAITING_BACK))
    @inject
    async def _waiting_back(
        callback: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        await handle_back_to_main(
            callback,
            state,
            card_fetcher=card_fetcher,
            log_event="track_a_back_to_main_from_waiting",
        )

    @router.callback_query(PeriodSub.filter(F.action == PeriodSubAction.COKE_BACK))
    @inject
    async def _coke_back(
        callback: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        await handle_back_to_main(
            callback,
            state,
            card_fetcher=card_fetcher,
            log_event="track_a_back_to_main_from_coke",
        )

    @router.callback_query(PeriodSub.filter(F.action == PeriodSubAction.COKE_FINISH))
    @inject
    async def _coke_finish(
        callback: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        finisher: FromDishka[CokeFinisher],
    ) -> None:
        await handle_finish_coke(
            callback,
            state,
            card_fetcher=card_fetcher,
            finisher=finisher,
        )

    return router
