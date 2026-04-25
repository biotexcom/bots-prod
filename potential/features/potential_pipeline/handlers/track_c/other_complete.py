"""[✅ Готово] single-event handler from sub-other (Phase S6 Phase 4).

Reads `contact_id` from `TrackCSub.callback_data` (PM-S6-0b). Fetches the
card to extract `track_c.other_event_id` (the previous_event_id required
by `OtherCompleter.complete_other`), then writes the
`action_completed(reason_code=done)` event and re-renders the main card.

Card moves to track_c.kind == CLOSED_SUCCESS -> Mode 1 NORMAL with empty
A/B tracks (Track C is hidden because it's CLOSED).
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
    TrackCSub,
    TrackCSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.services.protocols import CardFetcher, OtherCompleter

logger = structlog.get_logger(__name__)


def create_other_complete_router() -> Router:
    parent = Router(name="other_complete")

    @parent.callback_query(
        TrackCSub.filter(F.action == TrackCSubAction.OTHER_DONE),
    )
    @inject
    async def on_done(
        cb: CallbackQuery,
        callback_data: TrackCSub,
        state: FSMContext,
        completer: FromDishka[OtherCompleter],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        contact_id = callback_data.contact_id
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        prev = card.track_c.other_event_id
        if prev is None:
            logger.warning(
                "other_complete_no_active_other",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        # PM-S3-4: clear FSM before business logic (idempotent retries).
        await state.clear()
        await completer.complete_other(
            contact_id=contact_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
        )
        logger.info(
            "other_completed_committed",
            telegram_id=telegram_id,
            contact_id=contact_id,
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


__all__ = ["create_other_complete_router"]
