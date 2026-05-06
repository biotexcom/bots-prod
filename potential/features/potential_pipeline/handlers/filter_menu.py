"""Filter menu handlers (Phase S18b) — overlay-style: open/pick/reset/back.

Design §4.7: open = keyboard-only swap (text stays). Pick/reset = re-render
list text with filter keyboard. Back = keyboard-only swap to list keyboard.
Mutual exclusion with search: opening filter clears search_query.
"""

from __future__ import annotations

import structlog
from aiogram import F, Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.callbacks import (
    PotFilterMeta,
    PotFilterPick,
)
from potential.features.potential_pipeline.render.filter_view import (
    fire_and_forget_filter_keyboard,
    fire_and_forget_filter_with_list,
)
from potential.features.potential_pipeline.render.list_view import (
    build_list_keyboard,
    build_list_text,
)
from potential.features.potential_pipeline.templates.filter_menu import (
    FilterMenuTemplates,
)
from potential.models.enums import PotFilterAction
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import FilterCountsReader, ListPageFetcher
from potential.services.track_state.filter_migration import parse_filter_or_default

logger = structlog.get_logger(__name__)


async def handle_open_filter_menu(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    counts_reader: FilterCountsReader,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        logger.warning("pot_filter_menu_no_msg_id", telegram_id=tid)
        return
    ui = await session.get_ui_state(tid)
    active = parse_filter_or_default(ui["filter"])
    if ui["search_query"]:
        await session.save_ui_state(
            tid,
            page=1,
            filter_key=ui["filter"],
            opened_contact_id=ui["opened_contact_id"],
            search_query=None,
        )
        await state.set_state(None)
    counts = await counts_reader.compute_counts(tid)
    fire_and_forget_filter_keyboard(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        active=active,
        counts=counts,
    )


async def handle_pot_filter_pick(
    callback: CallbackQuery,
    callback_data: PotFilterPick,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    counts_reader: FilterCountsReader,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    ui = await session.get_ui_state(tid)
    active = parse_filter_or_default(ui["filter"])
    chosen = callback_data.category
    if active == chosen:
        callback_answer.text = FilterMenuTemplates.popup_already_active()
        return
    counts = await counts_reader.compute_counts(tid)
    if counts.get(chosen, 0) == 0:
        callback_answer.text = FilterMenuTemplates.popup_empty_in_category()
        return
    await session.save_ui_state(
        tid,
        page=1,
        filter_key=chosen.value,
        opened_contact_id=ui["opened_contact_id"],
        search_query=None,
    )
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        return
    page_data = await list_fetcher.fetch_page(tid, filter_=chosen, page=1)
    list_text = build_list_text(page_data)
    fire_and_forget_filter_with_list(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        list_text=list_text,
        active=chosen,
        counts=counts,
    )
    logger.info("pot_filter_picked", telegram_id=tid, filter=chosen.value)


async def handle_pot_filter_reset(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    counts_reader: FilterCountsReader,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    ui = await session.get_ui_state(tid)
    if ui["filter"] is None:
        callback_answer.text = FilterMenuTemplates.popup_nothing_to_reset()
        return
    await session.save_ui_state(
        tid,
        page=1,
        filter_key=None,
        opened_contact_id=ui["opened_contact_id"],
        search_query=None,
    )
    callback_answer.text = FilterMenuTemplates.popup_filter_reset()
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        return
    counts = await counts_reader.compute_counts(tid)
    page_data = await list_fetcher.fetch_page(tid, filter_=None, page=1)
    list_text = build_list_text(page_data)
    fire_and_forget_filter_with_list(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        list_text=list_text,
        active=None,
        counts=counts,
    )


async def handle_pot_filter_back_to_list(
    callback: CallbackQuery,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    ui = await session.get_ui_state(tid)
    active = parse_filter_or_default(ui["filter"])
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=ui["page"] or 1,
        search_query=ui["search_query"],
    )
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        return
    from libs.telegram.edit_message import edit_keyboard

    kb = build_list_keyboard(page_data)
    await edit_keyboard(
        callback.bot,
        chat_id=tid,
        message_id=msg_id,
        reply_markup=kb,
    )


def create_filter_menu_router() -> Router:
    router = Router(name="potential_pipeline_filter_menu")

    @router.callback_query(PotFilterMeta.filter(F.action == PotFilterAction.OPEN))
    @inject
    async def on_open(
        callback: CallbackQuery,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        counts_reader: FromDishka[FilterCountsReader],
    ) -> None:
        await handle_open_filter_menu(
            callback,
            state,
            session=session,
            trainee_session=trainee_session,
            counts_reader=counts_reader,
        )

    @router.callback_query(PotFilterPick.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_pick(
        callback: CallbackQuery,
        callback_data: PotFilterPick,
        callback_answer: CallbackAnswer,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        counts_reader: FromDishka[FilterCountsReader],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_filter_pick(
            callback,
            callback_data,
            callback_answer,
            session=session,
            trainee_session=trainee_session,
            counts_reader=counts_reader,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(PotFilterMeta.filter(F.action == PotFilterAction.RESET))
    @flags.callback_answer(pre=False)
    @inject
    async def on_reset(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        counts_reader: FromDishka[FilterCountsReader],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_filter_reset(
            callback,
            callback_answer,
            session=session,
            trainee_session=trainee_session,
            counts_reader=counts_reader,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(
        PotFilterMeta.filter(F.action == PotFilterAction.BACK_TO_LIST)
    )
    @inject
    async def on_back(
        callback: CallbackQuery,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_filter_back_to_list(
            callback,
            session=session,
            trainee_session=trainee_session,
            list_fetcher=list_fetcher,
        )

    return router
