"""Filter menu handlers — overlay-style: open/pick/reset/back/paginate.

Open = keyboard-only swap (clears search if active). Pick/reset = re-render
full list with list keyboard. Back = 3-level: sub→overlay, filter→categories,
none→list. Mutual exclusion with search: opening filter clears search_query.
"""

from __future__ import annotations

import structlog
from aiogram import F, Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from apps.potential.features.potential_pipeline.callbacks import (
    PotFilterMeta,
    PotFilterPage,
    PotFilterPick,
    PotSubFilterPick,
)
from apps.potential.features.potential_pipeline.render.filter_view import (
    fire_and_forget_filter_keyboard,
    fire_and_forget_filter_with_list,
)
from apps.potential.features.potential_pipeline.render.keyboard_parts import (
    DEAD_END_POPUP,
)
from apps.potential.features.potential_pipeline.render.list_view import (
    build_list_text,
    fire_and_forget_list_render,
)
from apps.potential.features.potential_pipeline.templates.filter_menu import (
    FilterMenuTemplates,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.models.enums import FilterCategory, PotFilterAction
from apps.potential.repositories.redis_potential_session import (
    SCREEN_LIST,
    RedisPotentialSession,
)
from apps.potential.services.protocols import FilterCountsReader, ListPageFetcher
from apps.potential.services.track_state.filter_migration import (
    parse_filter_or_default,
    parse_sub_filter_or_default,
)

logger = structlog.get_logger(__name__)


async def handle_open_filter_menu(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    counts_reader: FilterCountsReader,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    msg_id, ui = await session.get_handler_state(tid)
    if msg_id is None:
        logger.warning("pot_filter_menu_no_msg_id", telegram_id=tid)
        return
    active = parse_filter_or_default(ui["filter"])
    if ui["search_query"]:
        await session.save_ui_state(
            tid,
            page=1,
            filter_key=ui["filter"],
            opened_contact_id=ui["opened_contact_id"],
            search_query=None,
            sub_filter=None,
        )
        await state.set_state(None)
    current_sub = (
        parse_sub_filter_or_default(ui["sub_filter"])
        if not ui["search_query"]
        else None
    )
    counts = await counts_reader.compute_counts(tid)
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=ui["page"] or 1,
        sub_filter=current_sub,
        counts=counts,
    )
    fire_and_forget_filter_keyboard(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        active=active,
        counts=counts,
        data=page_data,
    )


async def handle_pot_filter_pick(
    callback: CallbackQuery,
    callback_data: PotFilterPick,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    counts_reader: FilterCountsReader,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    msg_id, ui = await session.get_handler_state(tid)
    active = parse_filter_or_default(ui["filter"])
    chosen = callback_data.category
    if active == chosen:
        if msg_id is None:
            logger.warning("pot_filter_reentry_no_msg_id", telegram_id=tid)
            return
        current_sub = parse_sub_filter_or_default(ui["sub_filter"])
        counts = await counts_reader.compute_counts(tid)
        page_data = await list_fetcher.fetch_page(
            tid,
            filter_=active,
            page=ui["page"] or 1,
            sub_filter=current_sub,
            counts=counts,
        )
        if not page_data.rows:
            callback_answer.text = FilterMenuTemplates.popup_empty_in_category()
            return
        list_text = build_list_text(page_data)
        fire_and_forget_filter_with_list(
            bot=callback.bot,
            chat_id=tid,
            message_id=msg_id,
            list_text=list_text,
            active=active,
            counts=counts,
            data=page_data,
            sub_counts=page_data.sub_counts,
            sub_filter=current_sub,
        )
        logger.info(
            "pot_filter_reentry",
            telegram_id=tid,
            filter=active.value if active else None,
        )
        return
    counts = await counts_reader.compute_counts(tid)
    if counts.get(chosen, 0) == 0:
        callback_answer.text = FilterMenuTemplates.popup_empty_in_category()
        return
    if msg_id is None:
        logger.warning("pot_filter_pick_no_msg_id", telegram_id=tid)
        return
    await session.save_ui_state(
        tid,
        page=1,
        filter_key=chosen.value,
        opened_contact_id=ui["opened_contact_id"],
        search_query=None,
        sub_filter=None,
    )
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=chosen,
        page=1,
        counts=counts,
    )
    list_text = build_list_text(page_data)
    fire_and_forget_filter_with_list(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        list_text=list_text,
        active=chosen,
        counts=page_data.counts,
        data=page_data,
        sub_counts=page_data.sub_counts,
    )
    logger.info("pot_filter_picked", telegram_id=tid, filter=chosen.value)


async def handle_pot_filter_reset(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    msg_id, ui = await session.get_handler_state(tid)
    if ui["filter"] is None:
        callback_answer.text = FilterMenuTemplates.popup_nothing_to_reset()
        return
    await session.save_ui_state(
        tid,
        page=1,
        filter_key=None,
        opened_contact_id=ui["opened_contact_id"],
        search_query=None,
        sub_filter=None,
    )
    callback_answer.text = FilterMenuTemplates.popup_filter_reset()
    if msg_id is None:
        logger.warning("pot_filter_reset_no_msg_id", telegram_id=tid)
        return
    page_data = await list_fetcher.fetch_page(tid, filter_=None, page=1)
    # fix (owner 2026-08-18): she lands on the LIST — stamp the screen so
    # the mirror repaints this page instead of skipping with card_not_open.
    await session.set_current_screen(tid, SCREEN_LIST)
    fire_and_forget_list_render(
        callback.bot,
        tid,
        page_data,
        msg_id=msg_id,
    )


async def handle_pot_filter_back_to_list(
    callback: CallbackQuery,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    msg_id, ui = await session.get_handler_state(tid)
    active = parse_filter_or_default(ui["filter"])
    current_sub = parse_sub_filter_or_default(ui["sub_filter"])

    if msg_id is None:
        logger.warning("pot_filter_back_no_msg_id", telegram_id=tid)
        return

    if active is not None:
        page_data = await list_fetcher.fetch_page(
            tid,
            filter_=active,
            page=ui["page"] or 1,
            sub_filter=current_sub,
        )
    else:
        page_data = await list_fetcher.fetch_page(
            tid,
            filter_=None,
            page=ui["page"] or 1,
            search_query=ui["search_query"],
        )
    # fix (owner 2026-08-18): she lands on the LIST — stamp the screen so
    # the mirror repaints this page instead of skipping with card_not_open.
    await session.set_current_screen(tid, SCREEN_LIST)
    fire_and_forget_list_render(callback.bot, tid, page_data, msg_id=msg_id)
    logger.info("pot_filter_back_to_list", telegram_id=tid)


async def handle_pot_filter_back_from_sub(
    callback: CallbackQuery,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    counts_reader: FilterCountsReader,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    msg_id, ui = await session.get_handler_state(tid)
    active = parse_filter_or_default(ui["filter"])
    current_sub = parse_sub_filter_or_default(ui["sub_filter"])

    if msg_id is None:
        logger.warning("pot_filter_back_from_sub_no_msg_id", telegram_id=tid)
        return
    if active is None:
        logger.warning("pot_filter_back_from_sub_no_active", telegram_id=tid)
        return

    await session.save_ui_state(
        tid,
        page=ui["page"] or 1,
        filter_key=active.value,
        opened_contact_id=ui["opened_contact_id"],
        search_query=None,
        sub_filter=current_sub.value if current_sub else None,
    )
    counts = await counts_reader.compute_counts(tid)
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=ui["page"] or 1,
        sub_filter=current_sub,
        counts=counts,
    )
    fire_and_forget_filter_with_list(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        list_text=build_list_text(page_data),
        active=active,
        counts=counts,
        data=page_data,
    )
    logger.info(
        "pot_filter_back_from_sub",
        telegram_id=tid,
        sub_filter=current_sub.value if current_sub else None,
    )


async def handle_pot_sub_filter_pick(
    callback: CallbackQuery,
    callback_data: PotSubFilterPick,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    chosen_sub = callback_data.sub

    msg_id, ui = await session.get_handler_state(tid)
    if msg_id is None:
        logger.warning("pot_sub_filter_no_msg_id", telegram_id=tid)
        return

    if ui["sub_filter"] == chosen_sub.value:
        callback_answer.text = FilterMenuTemplates.popup_sub_already_active()
        return

    active = parse_filter_or_default(ui["filter"])
    if active is None:
        return

    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=1,
        sub_filter=chosen_sub,
    )
    if page_data.sub_counts and page_data.sub_counts.get(chosen_sub, 0) == 0:
        callback_answer.text = FilterMenuTemplates.popup_empty_in_category()
        return

    await session.save_ui_state(
        tid,
        page=1,
        filter_key=active.value,
        opened_contact_id=None,
        search_query=None,
        sub_filter=chosen_sub.value,
    )
    list_text = build_list_text(page_data)
    fire_and_forget_filter_with_list(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        list_text=list_text,
        active=active,
        counts=page_data.counts,
        data=page_data,
        sub_filter=chosen_sub,
        sub_counts=page_data.sub_counts,
    )
    logger.info(
        "pot_sub_filter_picked",
        telegram_id=tid,
        filter=active.value,
        sub_filter=chosen_sub.value,
    )


async def handle_pot_filter_page(
    callback: CallbackQuery,
    callback_data: PotFilterPage,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id

    if callback_data.page <= 0:
        callback_answer.text = DEAD_END_POPUP[callback_data.page]()
        return

    msg_id, ui = await session.get_handler_state(tid)
    if msg_id is None:
        logger.warning("pot_filter_page_no_msg_id", telegram_id=tid)
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return
    active = parse_filter_or_default(ui["filter"])
    if active is None:
        active = FilterCategory.NEW

    current_sub = parse_sub_filter_or_default(ui["sub_filter"])

    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=callback_data.page,
        sub_filter=current_sub,
    )
    if not page_data.rows:
        callback_answer.text = FilterMenuTemplates.popup_empty_in_category()
        return
    await session.save_ui_state(
        tid,
        page=page_data.page,
        filter_key=active.value,
        opened_contact_id=None,
        search_query=None,
        sub_filter=current_sub.value if current_sub else None,
    )
    list_text = build_list_text(page_data)
    fire_and_forget_filter_with_list(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        list_text=list_text,
        active=active,
        counts=page_data.counts,
        data=page_data,
        sub_filter=current_sub,
        sub_counts=page_data.sub_counts,
    )
    logger.info("pot_filter_paginated", telegram_id=tid, page=page_data.page)


def create_filter_menu_router() -> Router:
    router = Router(name="potential_pipeline_filter_menu")

    @router.callback_query(PotFilterMeta.filter(F.action == PotFilterAction.OPEN))
    @inject
    async def on_open(
        callback: CallbackQuery,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        counts_reader: FromDishka[FilterCountsReader],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_open_filter_menu(
            callback,
            state,
            session=session,
            counts_reader=counts_reader,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(PotFilterPick.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_pick(
        callback: CallbackQuery,
        callback_data: PotFilterPick,
        callback_answer: CallbackAnswer,
        session: FromDishka[RedisPotentialSession],
        counts_reader: FromDishka[FilterCountsReader],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_filter_pick(
            callback,
            callback_data,
            callback_answer,
            session=session,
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
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_filter_reset(
            callback,
            callback_answer,
            session=session,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(
        PotFilterMeta.filter(F.action == PotFilterAction.BACK_TO_LIST)
    )
    @inject
    async def on_back(
        callback: CallbackQuery,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_filter_back_to_list(
            callback,
            session=session,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(
        PotFilterMeta.filter(F.action == PotFilterAction.BACK_FROM_SUB)
    )
    @inject
    async def on_back_from_sub(
        callback: CallbackQuery,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
        counts_reader: FromDishka[FilterCountsReader],
    ) -> None:
        await handle_pot_filter_back_from_sub(
            callback,
            session=session,
            list_fetcher=list_fetcher,
            counts_reader=counts_reader,
        )

    @router.callback_query(PotSubFilterPick.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_sub_filter_pick(
        callback: CallbackQuery,
        callback_data: PotSubFilterPick,
        callback_answer: CallbackAnswer,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_sub_filter_pick(
            callback,
            callback_data,
            callback_answer,
            session=session,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(PotFilterPage.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_filter_page(
        callback: CallbackQuery,
        callback_data: PotFilterPage,
        callback_answer: CallbackAnswer,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_filter_page(
            callback,
            callback_data,
            callback_answer,
            session=session,
            list_fetcher=list_fetcher,
        )

    return router
