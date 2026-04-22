"""Card handlers -- BACK_TO_LIST wires list render, 7 disabled actions popup."""

from __future__ import annotations

import structlog
from aiogram import Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from potential.common.popup import popup_if
from potential.features.potential_pipeline.callbacks import (
    CardAction,
    PotCard,
    PotFilter,
)
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher, ListPageFetcher

logger = structlog.get_logger(__name__)

# PERIOD removed in S4 -- dispatched via handle_period_entry.
_DISABLED_ACTIONS: frozenset[CardAction] = frozenset(
    {
        CardAction.ANALYSES,
        CardAction.OTHER,
        CardAction.FINAL,
        CardAction.HISTORY,
        CardAction.RETURN_TO_QUEUE,
        CardAction.ARCHIVE,
    }
)


async def handle_pot_card_action(
    callback: CallbackQuery,
    callback_data: PotCard,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    card_fetcher: CardFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id
    action = callback_data.action

    if action == CardAction.BACK_TO_LIST:
        ui = await session.get_ui_state(telegram_id)
        page = ui["page"] or 1
        await state.clear()
        msg_id = await session.get_msg_id(telegram_id)
        if msg_id is None:
            logger.warning("pot_back_no_msg_id", telegram_id=telegram_id)
            return
        page_data = await list_fetcher.fetch_page(
            telegram_id,
            filter_=None,
            page=page,
        )
        await session.save_ui_state(
            telegram_id,
            page=page,
            filter_key=ui["filter"],
            opened_contact_id=None,
        )
        fire_and_forget_list_render(
            callback.bot,
            telegram_id,
            page_data,
            msg_id=msg_id,
        )
        return

    if action == CardAction.PERIOD:
        # Lazy imports avoid loading Track A flow modules unless PERIOD clicked.
        from potential.features.potential_pipeline.handlers.track_a.dispatcher import (
            handle_period_entry,
        )
        from potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (  # noqa: E501
            enter_period_picker,
        )

        await handle_period_entry(
            callback,
            state,
            card_fetcher=card_fetcher,
            enter_period_picker=enter_period_picker,
        )
        return

    # Disabled card action -> dev popup.
    popup_if(
        callback_answer,
        condition=action in _DISABLED_ACTIONS,
        text=MainCardTemplates.popup_feature_in_development(),
    )


async def handle_pot_filter_stub(
    callback: CallbackQuery,
    callback_data: PotFilter,
    callback_answer: CallbackAnswer,
) -> None:
    # S2 stub: any PotFilter click pops dev popup. S7 wires real menu.
    callback_answer.text = MainCardTemplates.popup_feature_in_development()


def create_card_router() -> Router:
    router = Router(name="potential_pipeline_card")

    @router.callback_query(PotCard.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_card_action(
        callback: CallbackQuery,
        callback_data: PotCard,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        await handle_pot_card_action(
            callback,
            callback_data,
            callback_answer,
            state,
            session=session,
            list_fetcher=list_fetcher,
            card_fetcher=card_fetcher,
        )

    @router.callback_query(PotFilter.filter())
    @flags.callback_answer(pre=False)
    async def on_filter_stub(
        callback: CallbackQuery,
        callback_data: PotFilter,
        callback_answer: CallbackAnswer,
    ) -> None:
        await handle_pot_filter_stub(callback, callback_data, callback_answer)

    return router
