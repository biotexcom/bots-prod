"""Search handlers (Phase S18b §4.9) — open submenu, text input, reset, back.

Mutual exclusion with filter: opening search clears filter.
Text input accepted only in SearchSG.waiting_query state.
"""

from __future__ import annotations

import structlog
from aiogram import F, Router, flags
from aiogram.enums import ContentType
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.callbacks import PotSearchMeta
from potential.features.potential_pipeline.render.list_view import (
    build_list_text,
)
from potential.features.potential_pipeline.render.search_view import (
    build_search_keyboard,
    fire_and_forget_search_keyboard,
)
from potential.features.potential_pipeline.states import SearchSG
from potential.features.potential_pipeline.templates.list import ListTemplates
from potential.models.enums import PotSearchAction
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import ListPageFetcher
from potential.services.track_state.filter_migration import parse_filter_or_default

logger = structlog.get_logger(__name__)

_MAX_QUERY_LEN = 20


async def handle_open_search(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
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
            tid, page=1, filter_key=None,
            opened_contact_id=ui["opened_contact_id"],
            search_query=ui["search_query"],
        )
    await state.set_state(SearchSG.waiting_query)
    fire_and_forget_search_keyboard(
        bot=callback.bot, chat_id=tid, message_id=msg_id,
        query=ui["search_query"],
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
    except Exception:
        logger.debug("search_delete_msg_failed", telegram_id=tid)

    if len(query) > _MAX_QUERY_LEN:
        await message.answer(ListTemplates.popup_search_too_long())
        return

    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        return

    ui = await session.get_ui_state(tid)
    await session.save_ui_state(
        tid, page=1, filter_key=None,
        opened_contact_id=ui["opened_contact_id"],
        search_query=query if query else None,
    )

    page_data = await list_fetcher.fetch_page(
        tid, filter_=None, page=1, search_query=query if query else None,
    )
    list_text = build_list_text(page_data)
    search_kb = build_search_keyboard(query=query if query else None)
    from libs.telegram.edit_message import edit_message
    await edit_message(
        message.bot, chat_id=tid, message_id=msg_id,
        text=list_text, reply_markup=search_kb,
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
        tid, page=1, filter_key=None,
        opened_contact_id=ui["opened_contact_id"], search_query=None,
    )
    callback_answer.text = ListTemplates.popup_search_reset()
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        return
    page_data = await list_fetcher.fetch_page(tid, filter_=None, page=1)
    list_text = build_list_text(page_data)
    search_kb = build_search_keyboard(query=None)
    from libs.telegram.edit_message import edit_message
    await edit_message(
        callback.bot, chat_id=tid, message_id=msg_id,
        text=list_text, reply_markup=search_kb,
    )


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
    ui = await session.get_ui_state(tid)
    active = parse_filter_or_default(ui["filter"])
    page_data = await list_fetcher.fetch_page(
        tid, filter_=active, page=ui["page"] or 1,
        search_query=ui["search_query"],
    )
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        return
    from libs.telegram.edit_message import edit_keyboard
    from potential.features.potential_pipeline.render.list_view import (
        build_list_keyboard,
    )
    kb = build_list_keyboard(page_data)
    await edit_keyboard(callback.bot, chat_id=tid, message_id=msg_id, reply_markup=kb)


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
    ) -> None:
        await handle_open_search(
            callback, state,
            session=session, trainee_session=trainee_session,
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
            message, state,
            session=session, trainee_session=trainee_session,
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
            callback, callback_answer, state,
            session=session, trainee_session=trainee_session,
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
            callback, state,
            session=session, trainee_session=trainee_session,
            list_fetcher=list_fetcher,
        )

    return router
