"""Track B sub-card back + entry handlers.

S32: back buttons navigate to submenu 🧪🥼🤒 (not main card).
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.handlers.track_b.donor_verdict_ok import (
    enter_donor_verdict_picker,
)
from potential.features.potential_pipeline.render.sub_track_b_menu import (
    fire_and_forget_sub_track_b_menu_render,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


async def _re_render_submenu(
    cb: CallbackQuery,
    callback_data: TrackBSub,
    card_fetcher: CardFetcher,
    bot: Bot,
    settings: Settings,
    session: RedisPotentialSession,
    *,
    log_event: str,
) -> None:
    assert cb.from_user is not None
    assert cb.message is not None
    telegram_id = cb.from_user.id
    contact_id = callback_data.contact_id
    await session.set_current_screen(telegram_id, "submenu")
    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    fire_and_forget_sub_track_b_menu_render(
        bot,
        telegram_id,
        card=card,
        msg_id=cb.message.message_id,
        webapp_url=settings.call.webapp_url or "",
    )
    logger.info(log_event, telegram_id=telegram_id, contact_id=contact_id)


def create_sub_card_buttons_track_b_router() -> Router:
    parent = Router(name="track_b_sub_card_buttons")

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.WAITING_BACK),
    )
    @inject
    async def waiting_back(
        cb: CallbackQuery,
        callback_data: TrackBSub,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
        await _re_render_submenu(
            cb, callback_data, card_fetcher, bot, settings, session,
            log_event="track_b_waiting_back_to_submenu",
        )

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.RESULT_BACK),
    )
    @inject
    async def result_back(
        cb: CallbackQuery,
        callback_data: TrackBSub,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
        await _re_render_submenu(
            cb, callback_data, card_fetcher, bot, settings, session,
            log_event="track_b_result_back_to_submenu",
        )

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.TREATMENT_BACK),
    )
    @inject
    async def treatment_back(
        cb: CallbackQuery,
        callback_data: TrackBSub,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
        await _re_render_submenu(
            cb, callback_data, card_fetcher, bot, settings, session,
            log_event="track_b_treatment_back_to_submenu",
        )

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.DONOR_BACK),
    )
    @inject
    async def donor_back(
        cb: CallbackQuery,
        callback_data: TrackBSub,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
        await _re_render_submenu(
            cb, callback_data, card_fetcher, bot, settings, session,
            log_event="track_b_donor_back_to_submenu",
        )

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.DONOR_OK),
    )
    @inject
    async def donor_ok_entry(
        cb: CallbackQuery,
        callback_data: TrackBSub,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        assert cb.from_user is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        contact_id = callback_data.contact_id
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        prev = card.track_b.analysis_result_event_id
        if prev is None:
            logger.warning(
                "donor_ok_entry_no_analysis_result",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        await enter_donor_verdict_picker(
            cb,
            state,
            contact_id=contact_id,
            previous_event_id=prev,
        )

    return parent


__all__ = ["create_sub_card_buttons_track_b_router"]
