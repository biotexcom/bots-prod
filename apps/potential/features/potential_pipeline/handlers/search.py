"""Search handlers — open overlay, text input, reset, back, paginate.

Mutual exclusion with filter: opening search clears filter.
Text input accepted only in SearchSG.waiting_query state.
"""

from __future__ import annotations

import structlog
from aiogram import F, Router, flags
from aiogram.enums import ContentType
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.potential.features.potential_pipeline.callbacks import (
    PotSearchMeta,
    PotSearchPage,
)
from apps.potential.features.potential_pipeline.render.keyboard_parts import (
    DEAD_END_POPUP,
)
from apps.potential.features.potential_pipeline.render.list_view import (
    build_list_text,
    fire_and_forget_list_render,
)
from apps.potential.features.potential_pipeline.render.search_view import (
    fire_and_forget_search_keyboard,
    fire_and_forget_search_with_list,
)
from apps.potential.features.potential_pipeline.states import SearchSG
from apps.potential.features.potential_pipeline.templates.list import ListTemplates
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.models.enums import PotSearchAction
from apps.potential.repositories.redis_potential_session import (
    SCREEN_LIST,
    RedisPotentialSession,
)
from apps.potential.services.protocols import ListPageFetcher
from apps.potential.services.track_state.filter_migration import parse_filter_or_default

logger = structlog.get_logger(__name__)

_MAX_QUERY_LEN = 20


async def handle_open_search(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        logger.warning("pot_search_open_no_msg_id", telegram_id=tid)
        return
    ui = await session.get_ui_state(tid)
    if ui["filter"]:
        await session.save_ui_state(
            tid,
            page=1,
            filter_key=None,
            opened_contact_id=ui["opened_contact_id"],
            search_query=ui["search_query"],
        )
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=None,
        page=ui["page"] or 1,
        search_query=ui["search_query"],
    )
    await state.set_state(SearchSG.waiting_query)
    fire_and_forget_search_keyboard(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        query=ui["search_query"],
        data=page_data,
    )
    logger.info("pot_search_opened", telegram_id=tid)


async def handle_search_text_input(
    message: Message,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert message.from_user is not None
    assert message.bot is not None
    tid = message.from_user.id
    query = (message.text or "").strip()

    try:
        await message.delete()
    except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError):
        logger.warning("search_delete_msg_failed", telegram_id=tid)

    if len(query) > _MAX_QUERY_LEN:
        await message.answer(ListTemplates.popup_search_too_long())
        return

    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        logger.warning("pot_search_text_no_msg_id", telegram_id=tid)
        return

    query_or_none = query or None
    ui = await session.get_ui_state(tid)
    await session.save_ui_state(
        tid,
        page=1,
        filter_key=None,
        opened_contact_id=ui["opened_contact_id"],
        search_query=query_or_none,
    )

    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=None,
        page=1,
        search_query=query_or_none,
    )
    # fix (owner 2026-08-18): she lands on the LIST — stamp the screen so
    # the mirror repaints this page instead of skipping with card_not_open.
    await session.set_current_screen(tid, SCREEN_LIST)
    list_text = build_list_text(page_data)
    fire_and_forget_search_with_list(
        bot=message.bot,
        chat_id=tid,
        message_id=msg_id,
        list_text=list_text,
        query=query_or_none,
        data=page_data,
    )
    logger.info("pot_search_applied", telegram_id=tid, query=query)


async def handle_search_reset(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    ui = await session.get_ui_state(tid)
    if not ui["search_query"]:
        callback_answer.text = ListTemplates.popup_search_nothing_to_reset()
        return
    await session.save_ui_state(
        tid,
        page=1,
        filter_key=None,
        opened_contact_id=ui["opened_contact_id"],
        search_query=None,
    )
    callback_answer.text = ListTemplates.popup_search_reset()
    # B9: reset behaves like filter reset — exit the search overlay back to the
    # plain list (filter None, page 1), not a search-shaped re-render.
    await state.set_state(None)
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        logger.warning("pot_search_reset_no_msg_id", telegram_id=tid)
        return
    page_data = await list_fetcher.fetch_page(tid, filter_=None, page=1)
    # fix (owner 2026-08-18): she lands on the LIST — stamp the screen so
    # the mirror repaints this page instead of skipping with card_not_open.
    await session.set_current_screen(tid, SCREEN_LIST)
    fire_and_forget_list_render(callback.bot, tid, page_data, msg_id=msg_id)


async def handle_search_back(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    await state.set_state(None)
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        logger.warning("pot_search_back_no_msg_id", telegram_id=tid)
        return
    ui = await session.get_ui_state(tid)
    active = parse_filter_or_default(ui["filter"])
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=ui["page"] or 1,
        search_query=ui["search_query"],
    )
    # fix (owner 2026-08-18): she lands on the LIST — stamp the screen so
    # the mirror repaints this page instead of skipping with card_not_open.
    await session.set_current_screen(tid, SCREEN_LIST)
    fire_and_forget_list_render(
        callback.bot,
        tid,
        page_data,
        msg_id=msg_id,
    )


async def handle_pot_search_page(
    callback: CallbackQuery,
    callback_data: PotSearchPage,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id

    if callback_data.page <= 0:
        callback_answer.text = DEAD_END_POPUP[callback_data.page]()
        return

    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        logger.warning("pot_search_page_no_msg_id", telegram_id=tid)
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return

    ui = await session.get_ui_state(tid)
    query = ui["search_query"]
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=None,
        page=callback_data.page,
        search_query=query,
    )
    await session.save_ui_state(
        tid,
        page=page_data.page,
        filter_key=None,
        opened_contact_id=None,
        search_query=query,
    )

    # fix (owner 2026-08-18): she lands on the LIST — stamp the screen so
    # the mirror repaints this page instead of skipping with card_not_open.
    await session.set_current_screen(tid, SCREEN_LIST)
    list_text = build_list_text(page_data)
    fire_and_forget_search_with_list(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        list_text=list_text,
        query=query,
        data=page_data,
    )
    logger.info("pot_search_paginated", telegram_id=tid, page=page_data.page)


def create_search_router() -> Router:
    router = Router(name="potential_pipeline_search")

    @router.callback_query(
        PotSearchMeta.filter(F.action == PotSearchAction.OPEN),
    )
    @inject
    async def on_open(
        callback: CallbackQuery,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_open_search(
            callback,
            state,
            session=session,
            trainee_session=trainee_session,
            list_fetcher=list_fetcher,
        )

    @router.message(
        StateFilter(SearchSG.waiting_query),
        F.content_type == ContentType.TEXT,
    )
    @inject
    async def on_text(
        message: Message,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_search_text_input(
            message,
            state,
            session=session,
            trainee_session=trainee_session,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(
        PotSearchMeta.filter(F.action == PotSearchAction.RESET),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_reset(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_search_reset(
            callback,
            callback_answer,
            state,
            session=session,
            trainee_session=trainee_session,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(
        PotSearchMeta.filter(F.action == PotSearchAction.BACK),
    )
    @inject
    async def on_back(
        callback: CallbackQuery,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_search_back(
            callback,
            state,
            session=session,
            trainee_session=trainee_session,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(PotSearchPage.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_search_page(
        callback: CallbackQuery,
        callback_data: PotSearchPage,
        callback_answer: CallbackAnswer,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_search_page(
            callback,
            callback_data,
            callback_answer,
            session=session,
            trainee_session=trainee_session,
            list_fetcher=list_fetcher,
        )

    return router
