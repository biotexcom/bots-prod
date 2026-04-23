"""[✅ Пришла] single-event handler from sub-analyses-waiting (Phase S5)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.common.time import business_today
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.sub_analyses_result import (
    fire_and_forget_sub_analyses_result_render,
)
from potential.services.protocols import AnalysisSubmissionMarker, CardFetcher

logger = structlog.get_logger(__name__)


def create_analyses_submit_router() -> Router:
    parent = Router(name="analyses_submit")

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.WAITING_ARRIVED),
    )
    @inject
    async def on_arrived(
        cb: CallbackQuery,
        state: FSMContext,
        marker: FromDishka[AnalysisSubmissionMarker],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        contact_id = int(data.get("contact_id", 0))
        if contact_id == 0:
            logger.warning(
                "analyses_submit_no_contact_id",
                telegram_id=telegram_id,
            )
            return
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        prev = card.track_b.appointment_event_id
        if prev is None:
            logger.warning(
                "analyses_submit_no_active_appointment",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        await marker.mark_analysis_submitted(
            contact_id=contact_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            submitted_at=business_today(),
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_analyses_result_render(
            bot,
            telegram_id,
            contact=card2.contact,
            state=card2.track_b,
            msg_id=cb.message.message_id,
        )

    return parent


__all__ = ["create_analyses_submit_router"]
