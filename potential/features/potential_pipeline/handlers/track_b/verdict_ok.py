"""[✅ Всё ок] single-event verdict handler from sub-analyses-result."""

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
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.services.protocols import AnalysisVerdictRecorder, CardFetcher

logger = structlog.get_logger(__name__)


def create_verdict_ok_router() -> Router:
    parent = Router(name="verdict_ok")

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.VERDICT_OK),
    )
    @inject
    async def on_verdict_ok(
        cb: CallbackQuery,
        state: FSMContext,
        recorder: FromDishka[AnalysisVerdictRecorder],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        contact_id = int(data.get("contact_id", 0))
        if contact_id == 0:
            logger.warning(
                "verdict_ok_no_contact_id",
                telegram_id=telegram_id,
            )
            return
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        prev = card.track_b.submitted_event_id
        if prev is None:
            logger.warning(
                "verdict_record_no_active_submission",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        await recorder.record_verdict_ok(
            contact_id=contact_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card2,
            msg_id=cb.message.message_id,
            webapp_url=settings.call.webapp_url or "",
        )

    return parent


__all__ = ["create_verdict_ok_router"]
