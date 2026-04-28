"""List handlers -- page navigation + open card + refresh + dead-end popups.

Handler logic is extracted into module-level async functions so tests can
call them directly with AsyncMock DI. `create_list_router` only wires the
Dishka `@inject` adapters.
"""

from __future__ import annotations

import structlog
from aiogram import Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.callbacks import (
    PotListOpen,
    PotListPage,
    PotRefresh,
)
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.states import CardSG
from potential.features.potential_pipeline.templates.list import ListTemplates
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher, ListPageFetcher
from potential.services.track_state.filter_migration import parse_filter_or_default

logger = structlog.get_logger(__name__)


async def handle_pot_list_page(
    callback: CallbackQuery,
    callback_data: PotListPage,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    list_fetcher: ListPageFetcher,
) -> None:
    """Page navigation + dead-end sentinel popups (PM-S11-3 / spec §2.2).

    page sentinels:
      0  → ⏮ dead-end ("Вы на первой странице")
      -1 → ◀ dead-end ("Назад нет")
      -2 → ▶ dead-end ("Дальше нет")
      -3 → ⏭ dead-end ("Вы на последней странице")
    """
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    if callback_data.page <= 0:
        callback_answer.text = _DEAD_END_POPUP[callback_data.page]()
        return

    msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if msg_id is None:
        logger.warning("pot_list_page_no_msg_id", telegram_id=telegram_id)
        return

    page = callback_data.page
    ui_state = await session.get_ui_state(telegram_id)
    filter_key = ui_state["filter"]
    active = parse_filter_or_default(filter_key)
    page_data = await list_fetcher.fetch_page(
        telegram_id,
        filter_=active,
        page=page,
    )
    await session.save_ui_state(
        telegram_id,
        page=page_data.page,
        filter_key=filter_key,
        opened_contact_id=None,
    )
    fire_and_forget_list_render(
        callback.bot,
        telegram_id,
        page_data,
        msg_id=msg_id,
    )


_DEAD_END_POPUP = {
    0: ListTemplates.popup_already_first_page,
    -1: ListTemplates.popup_no_prev_page,
    -2: ListTemplates.popup_no_next_page,
    -3: ListTemplates.popup_already_last_page,
}


async def handle_pot_refresh(
    callback: CallbackQuery,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    list_fetcher: ListPageFetcher,
) -> None:
    """Phase S11 — re-render list preserving filter + page (subject to clamp)."""
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if msg_id is None:
        logger.warning("pot_refresh_no_msg_id", telegram_id=telegram_id)
        return

    ui_state = await session.get_ui_state(telegram_id)
    filter_key = ui_state["filter"]
    active = parse_filter_or_default(filter_key)
    page = ui_state["page"] or 1
    page_data = await list_fetcher.fetch_page(
        telegram_id,
        filter_=active,
        page=page,
    )
    # Persist clamped page (the service may have clamped down).
    await session.save_ui_state(
        telegram_id,
        page=page_data.page,
        filter_key=filter_key,
        opened_contact_id=None,
    )
    fire_and_forget_list_render(
        callback.bot,
        telegram_id,
        page_data,
        msg_id=msg_id,
    )
    logger.info(
        "pot_list_refreshed",
        telegram_id=telegram_id,
        page=page_data.page,
        filter=filter_key,
    )


async def handle_pot_list_open(
    callback: CallbackQuery,
    callback_data: PotListOpen,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    card_fetcher: CardFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if msg_id is None:
        logger.warning("pot_open_no_msg_id", telegram_id=telegram_id)
        return

    await state.update_data(contact_id=callback_data.contact_id)
    await state.set_state(CardSG.viewing)
    ui_state = await session.get_ui_state(telegram_id)
    await session.save_ui_state(
        telegram_id,
        page=ui_state["page"] or 1,
        filter_key=ui_state["filter"],
        opened_contact_id=callback_data.contact_id,
    )
    card = None
    missing = False
    try:
        card = await card_fetcher.fetch_card(
            contact_id=callback_data.contact_id,
            telegram_id=telegram_id,
        )
    except* ContactNotFoundError:
        missing = True
    if missing:
        callback_answer.text = MainCardTemplates.popup_contact_not_found()
        logger.warning(
            "pot_open_contact_missing",
            telegram_id=telegram_id,
            contact_id=callback_data.contact_id,
        )
        return
    assert card is not None
    fire_and_forget_card_render(
        callback.bot,
        telegram_id,
        card,
        msg_id=msg_id,
    )
    logger.info(
        "pot_card_opened",
        telegram_id=telegram_id,
        contact_id=callback_data.contact_id,
    )


def create_list_router() -> Router:
    router = Router(name="potential_pipeline_list")

    @router.callback_query(PotListPage.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_page(
        callback: CallbackQuery,
        callback_data: PotListPage,
        callback_answer: CallbackAnswer,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_list_page(
            callback,
            callback_data,
            callback_answer,
            session=session,
            trainee_session=trainee_session,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(PotRefresh.filter())
    @inject
    async def on_refresh(
        callback: CallbackQuery,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_refresh(
            callback,
            session=session,
            trainee_session=trainee_session,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(PotListOpen.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_open(
        callback: CallbackQuery,
        callback_data: PotListOpen,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        await handle_pot_list_open(
            callback,
            callback_data,
            callback_answer,
            state,
            session=session,
            trainee_session=trainee_session,
            card_fetcher=card_fetcher,
        )

    return router
