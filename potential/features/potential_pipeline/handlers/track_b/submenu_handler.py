"""S32: AnalysesMenuSub BACK handler — returns to main card from submenu.

Stage button clicks (ANALYSES/DOCTOR_1ST/TREATMENT/DOCTOR_2ND) are dispatched
through the existing handle_analyses_entry in dispatcher.py via the card.py
delegation pattern (CardAction.ANALYSES still works for stage dispatch).
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from potential.features.potential_pipeline.callbacks import (
    AnalysesMenuAction,
    AnalysesMenuSub,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


def create_analyses_menu_router() -> Router:
    router = Router(name="potential_pipeline_analyses_menu")

    @router.callback_query(
        AnalysesMenuSub.filter(F.action == AnalysesMenuAction.BACK),
    )
    @inject
    async def analyses_menu_back(
        cb: CallbackQuery,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
        assert cb.from_user is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        ui_state = await session.get_ui_state(telegram_id)
        contact_id = ui_state.get("opened_contact_id")
        if contact_id is None:
            logger.warning("analyses_menu_back_no_contact", telegram_id=telegram_id)
            return
        await session.set_current_screen(telegram_id, "card")
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=cb.message.message_id,
            webapp_url=settings.call.webapp_url or "",
        )
        logger.info(
            "analyses_menu_back_to_main",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    return router
