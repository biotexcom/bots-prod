"""Filter menu handlers (Phase S7) — open / pick / reset / back-to-list.

Disjoint `flt:` (PotFilterPick) and `flm:` (PotFilterMeta) prefixes from
`PotCard` (`c:`) → safe to register as a sibling router. Module-level
`handle_*` async helpers exposed for direct test invocation.
"""

from __future__ import annotations

import structlog
from aiogram import F, Router, flags
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.callbacks import (
    PotFilterMeta,
    PotFilterPick,
)
from potential.features.potential_pipeline.render.filter_view import (
    fire_and_forget_filter_render,
)
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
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
    raw_filter = ui["filter"]
    active = parse_filter_or_default(raw_filter)
    counts = await counts_reader.compute_counts(tid)
    fire_and_forget_filter_render(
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
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    ui = await session.get_ui_state(tid)
    raw_filter = ui["filter"]
    active = parse_filter_or_default(raw_filter)
    chosen = callback_data.category

    # Already active -> popup, no-op.
    if active == chosen:
        callback_answer.text = FilterMenuTemplates.popup_already_active()
        return

    # Re-fetch counts (PM-S7-2 fresh-on-click) to catch zero-state.
    counts = await counts_reader.compute_counts(tid)
    if counts.get(chosen, 0) == 0:
        callback_answer.text = FilterMenuTemplates.popup_empty_in_category()
        return

    # Persist new filter; reset page to 1 (potential-list-ui.md mandates).
    await session.save_ui_state(
        tid,
        page=1,
        filter_key=chosen.value,
        opened_contact_id=ui["opened_contact_id"],
    )
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        logger.warning("pot_filter_pick_no_msg_id", telegram_id=tid)
        return
    fire_and_forget_filter_render(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        active=chosen,
        counts=counts,
    )


async def handle_pot_filter_reset(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    counts_reader: FilterCountsReader,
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
    )
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        return
    counts = await counts_reader.compute_counts(tid)
    fire_and_forget_filter_render(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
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
    """Apply current filter and re-render the LIST (closes the menu)."""
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    ui = await session.get_ui_state(tid)
    raw_filter = ui["filter"]
    active = parse_filter_or_default(raw_filter)
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=ui["page"] or 1,
    )
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        return
    fire_and_forget_list_render(
        callback.bot,
        tid,
        page_data,
        msg_id=msg_id,
    )


def create_filter_menu_router() -> Router:
    router = Router(name="potential_pipeline_filter_menu")

    @router.callback_query(
        PotFilterMeta.filter(F.action == PotFilterAction.OPEN),
    )
    @inject
    async def on_open(
        callback: CallbackQuery,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        counts_reader: FromDishka[FilterCountsReader],
    ) -> None:
        await handle_open_filter_menu(
            callback,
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
    ) -> None:
        await handle_pot_filter_pick(
            callback,
            callback_data,
            callback_answer,
            session=session,
            trainee_session=trainee_session,
            counts_reader=counts_reader,
        )

    @router.callback_query(
        PotFilterMeta.filter(F.action == PotFilterAction.RESET),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_reset(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        counts_reader: FromDishka[FilterCountsReader],
    ) -> None:
        await handle_pot_filter_reset(
            callback,
            callback_answer,
            session=session,
            trainee_session=trainee_session,
            counts_reader=counts_reader,
        )

    @router.callback_query(
        PotFilterMeta.filter(F.action == PotFilterAction.BACK_TO_LIST),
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
