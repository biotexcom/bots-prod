"""Tab-switch handler: trainee taps 💎 Потенциальные → switch to potential surface (Phase S5b).

Registered in the POTENTIAL router because the user lands on the potential
surface (candidate list). Cross-imports from `call_bot/` are required because
RedisTraineeSession + MainMessageService are call_bot-owned (the canonical
trainee-session store; flagged for promotion to libs/ in Follow-up F4).
"""

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from libs.templates.main_keyboard import POTENTIAL_LABELS
from potential.features.potential_pipeline.render.list_view import (
    build_list_keyboard,
    build_list_text,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import ListPageFetcher

logger = structlog.get_logger(__name__)


def create_tab_switch_to_potential_router() -> Router:
    router = Router(name="potential_tab_switch_to_potential")

    @router.message(F.text.in_(POTENTIAL_LABELS))
    @inject
    async def on_switch(
        message: Message,
        state: FSMContext,
        trainee_session: FromDishka[RedisTraineeSession],
        pot_session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
        main_msg: FromDishka[MainMessageService],
    ) -> None:
        assert message.from_user is not None
        tid = message.from_user.id

        main_msg_id = await trainee_session.get_main_msg_id(tid)
        if main_msg_id is None:
            logger.warning("tab_switch_no_main_msg", telegram_id=tid)
            return

        # Abandon any mid-FSM flow — tab-switch is decisive (PM-S5b-5).
        await state.clear()

        ui = await pot_session.get_ui_state(tid)
        page = max(ui["page"], 1)
        # S2 contract: fetch_page ignores filter; filter wiring lands in S7.
        page_data = await list_fetcher.fetch_page(
            tid, filter_=None, page=page
        )
        text = build_list_text(page_data)
        kb = build_list_keyboard(page_data)

        await main_msg.render_main(
            tid,
            active_tab="potential",
            main_msg_id=main_msg_id,
            content_text=text,
            content_kb=kb,
        )
        # Clear opened_contact_id — list always shows after tab switch.
        await pot_session.save_ui_state(
            tid, page=page, filter_key=ui["filter"], opened_contact_id=None
        )
        logger.info("tab_switched_to_potential", telegram_id=tid)

    return router
