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

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from apps.potential.features.potential_pipeline.callbacks import (
    PotListOpen,
    PotListPage,
    PotRefresh,
)
from apps.potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.features.potential_pipeline.states import CardSG
from apps.potential.features.potential_pipeline.templates.list import ListTemplates
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.models.enums import FilterCategory
from apps.potential.repositories.redis_potential_session import (
    SCREEN_LIST,
    RedisPotentialSession,
)
from apps.potential.services.protocols import CardFetcher, ListPageFetcher
from apps.potential.services.track_state.filter_migration import parse_filter_or_default
from libs.core.config import Settings
from libs.core.errors import ContactNotFoundError

logger = structlog.get_logger(__name__)


_DEAD_END_POPUP = {
    0: ListTemplates.popup_already_first_page,
    -1: ListTemplates.popup_no_prev_page,
    -2: ListTemplates.popup_no_next_page,
    -3: ListTemplates.popup_already_last_page,
}


def _resolve_active_filter(
    filter_key: str | None,
) -> tuple[FilterCategory | None, str | None]:
    """Convert persisted filter_key → (active enum, canonical string).

    PM-S11-9: stale legacy values get migrated. PM-S11-16: unknown values
    log WARN and are normalised to None (no filter applied) so the next
    save_ui_state replaces the stale string with a valid one — preventing
    repeat WARN logs on every refresh/page click.
    """
    active = parse_filter_or_default(filter_key)
    if active is None:
        return None, None
    return active, active.value


async def handle_pot_list_page(
    callback: CallbackQuery,
    callback_data: PotListPage,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
) -> None:
    """Page navigation + dead-end sentinel popups (PM-S11-3 / spec §2.2).

    page sentinels (must stay in sync with `PotListPage` docstring +
    `build_list_keyboard`):
      0  → ⏮ pressed on first page  → popup_already_first_page
      -1 → ◀ pressed on first page  → popup_no_prev_page
      -2 → ▶ pressed on last page   → popup_no_next_page
      -3 → ⏭ pressed on last page  → popup_already_last_page
    """
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    if callback_data.page <= 0:
        callback_answer.text = _DEAD_END_POPUP[callback_data.page]()
        return

    msg_id, ui_state = await session.get_handler_state(telegram_id)
    if msg_id is None:
        logger.warning("pot_list_page_no_msg_id", telegram_id=telegram_id)
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return

    active, canonical_filter_key = _resolve_active_filter(ui_state["filter"])
    page_data = await list_fetcher.fetch_page(
        telegram_id,
        filter_=active,
        page=callback_data.page,
        search_query=ui_state["search_query"],
    )
    await session.save_ui_state(
        telegram_id,
        page=page_data.page,
        filter_key=canonical_filter_key,
        opened_contact_id=None,
        search_query=ui_state["search_query"],
    )
    # fix-3 §4.8: she is standing on the LIST — name that screen so the mirror
    # repaints the page she is reading instead of guessing.
    await session.set_current_screen(telegram_id, SCREEN_LIST)
    fire_and_forget_list_render(
        callback.bot,
        telegram_id,
        page_data,
        msg_id=msg_id,
    )


async def handle_pot_refresh(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
) -> None:
    """Phase S18b §4.5: reset filter + search, page → 1, popup with time."""
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    msg_id, ui = await session.get_handler_state(telegram_id)
    if msg_id is None:
        logger.warning("pot_refresh_no_msg_id", telegram_id=telegram_id)
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return

    await session.save_ui_state(
        telegram_id,
        page=1,
        filter_key=None,
        opened_contact_id=ui["opened_contact_id"],
        search_query=None,
    )
    await state.set_state(None)

    # 🔄 Обновить = explicit "give me fresh data" → bust the cache before fetch.
    await list_fetcher.invalidate(telegram_id)
    page_data = await list_fetcher.fetch_page(
        telegram_id,
        filter_=None,
        page=1,
    )
    # fix-3 §4.8: she is standing on the LIST — name that screen so the mirror
    # repaints the page she is reading instead of guessing.
    await session.set_current_screen(telegram_id, SCREEN_LIST)
    fire_and_forget_list_render(
        callback.bot,
        telegram_id,
        page_data,
        msg_id=msg_id,
    )

    from libs.core.timezone import now_tashkent

    time_str = now_tashkent().strftime("%H:%M")
    callback_answer.text = ListTemplates.popup_refreshed(time_str=time_str)
    logger.info(
        "pot_list_refreshed",
        telegram_id=telegram_id,
        reset_filter=True,
    )


async def handle_pot_list_open(  # noqa: PLR0913
    callback: CallbackQuery,
    callback_data: PotListOpen,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    card_fetcher: CardFetcher,
    settings: FromDishka[Settings],
    main_msg: MainMessageService,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if msg_id is None:
        logger.warning("pot_open_no_msg_id", telegram_id=telegram_id)
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return

    await state.update_data(contact_id=callback_data.contact_id)
    await state.set_state(CardSG.viewing)
    ui_state = await session.get_ui_state(telegram_id)
    await session.save_ui_state(
        telegram_id,
        page=ui_state["page"] or 1,
        filter_key=ui_state["filter"],
        opened_contact_id=callback_data.contact_id,
        search_query=ui_state["search_query"],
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
        await session.save_ui_state(
            telegram_id,
            page=ui_state["page"] or 1,
            filter_key=ui_state["filter"],
            opened_contact_id=None,
            search_query=ui_state["search_query"],
        )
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
        webapp_url=settings.call.webapp_url,
    )
    await main_msg.set_anchor_block(
        telegram_id, blocked_tabs=frozenset({"obzvon", "qa"})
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
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_list_page(
            callback,
            callback_data,
            callback_answer,
            session=session,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(PotRefresh.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_refresh(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_refresh(
            callback,
            callback_answer,
            state,
            session=session,
            list_fetcher=list_fetcher,
        )

    @router.callback_query(PotListOpen.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_open(  # noqa: PLR0913
        callback: CallbackQuery,
        callback_data: PotListOpen,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        card_fetcher: FromDishka[CardFetcher],
        settings: FromDishka[Settings],
        main_msg: FromDishka[MainMessageService],
    ) -> None:
        await handle_pot_list_open(
            callback,
            callback_data,
            callback_answer,
            state,
            session=session,
            trainee_session=trainee_session,
            card_fetcher=card_fetcher,
            settings=settings,
            main_msg=main_msg,
        )

    return router
