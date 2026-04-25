"""PotCard.FINAL dispatcher + FinalSub.BACK handler -- Phase S6 Phase 6.

The main-card `[🏁 Финал]` click is routed by `card.py::handle_pot_card_action`
when `action == CardAction.FINAL`. This module exposes:

  * `handle_finale_entry(cb, state, *, card_fetcher, ..., bot, settings)`
    -- module-level so unit tests can call it without Dishka.
    Re-fetches card via `card_fetcher.fetch_card`, branches on
    `card.finale_preconditions.met`:
      - `met=False` -> `callback_answer.text = popup_finale_preconditions_not_met()`.
      - `met=True`  -> fire-and-forget `render_sub_finale(...)`.

  * `create_finale_back_router()` -- `FinalSub(action=BACK)` callback handler
    that re-renders the main card. Stays in the dispatcher module to keep
    the joined / not-joined handlers focused on terminal writes only.
    Doesn't touch FSM (BACK from finale sub-card never followed a SAVE that
    cleared state -- but per PM-S6-0b we read `contact_id` from CallbackData
    regardless).

Lazy import of `render_sub_finale` keeps the dispatcher module-import cheap
when other features run (mirrors `track_a/dispatcher.py` pattern).
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from libs.config import Settings
from potential.features.potential_pipeline.callbacks import (
    FinalSub,
    FinalSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_finale import (
    fire_and_forget_sub_finale_render,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


async def handle_finale_entry(
    cb: CallbackQuery,
    callback_answer: CallbackAnswer,
    *,
    contact_id: int,
    card_fetcher: CardFetcher,
    bot: Bot,
) -> None:
    """[🏁 Финал] click on the main card. Render sub-card or popup.

    Called by `handle_pot_card_action` when `action == CardAction.FINAL`. The
    caller has already done the Mode-guard check (`card.mode in {REJECTED,
    IN_PROGRAM, NOT_JOINED}` -> popup) and re-fetched the card; the
    contact_id arg is the value from FSM data (set by `PotListOpen`). We
    fetch the card a second time INSIDE this handler because the
    `Mode-guard` fetch is logged separately and we want the freshest
    `finale_preconditions` here -- but in steady state the dispatcher is the
    only fetch site for FINAL.
    """
    assert cb.from_user is not None
    assert cb.message is not None
    telegram_id = cb.from_user.id
    msg_id = cb.message.message_id

    contact_missing = False
    try:
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* ContactNotFoundError:
        contact_missing = True
    if contact_missing:
        callback_answer.text = MainCardTemplates.popup_contact_not_found()
        logger.warning(
            "finale_dispatch_contact_not_found",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return

    if not card.finale_preconditions.met:
        callback_answer.text = MainCardTemplates.popup_finale_preconditions_not_met()
        logger.info(
            "finale_preconditions_not_met_popup_shown",
            telegram_id=telegram_id,
            contact_id=contact_id,
            has_coke=card.finale_preconditions.previous_coke_event_id is not None,
            has_analysis_ok=card.finale_preconditions.previous_analysis_event_id
            is not None,
        )
        return

    # Preconditions met: edit the main message into the finale sub-card.
    fire_and_forget_sub_finale_render(bot, telegram_id, card, msg_id=msg_id)
    logger.info(
        "finale_sub_card_rendered",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )


async def handle_finale_back(
    cb: CallbackQuery,
    callback_data: FinalSub,
    *,
    card_fetcher: CardFetcher,
    bot: Bot,
    settings: Settings,
) -> None:
    """[◀ Назад] from finale sub-card — re-render the main card."""
    assert cb.from_user is not None
    assert cb.message is not None
    telegram_id = cb.from_user.id
    contact_id = callback_data.contact_id
    msg_id = cb.message.message_id

    contact_missing = False
    try:
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* ContactNotFoundError:
        contact_missing = True
    if contact_missing:
        logger.warning(
            "finale_back_contact_not_found",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return

    fire_and_forget_card_render(
        bot,
        telegram_id,
        card,
        msg_id=msg_id,
        webapp_url=settings.call.webapp_url or "",
    )
    logger.info(
        "finale_back_rendered",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )


def create_finale_back_router() -> Router:
    """Router for the BACK button on the finale sub-card."""
    router = Router(name="potential_pipeline_finale_back")

    @router.callback_query(FinalSub.filter(F.action == FinalSubAction.BACK))
    @inject
    async def on_back(
        cb: CallbackQuery,
        callback_data: FinalSub,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        await handle_finale_back(
            cb,
            callback_data,
            card_fetcher=card_fetcher,
            bot=bot,
            settings=settings,
        )

    return router


__all__ = [
    "create_finale_back_router",
    "handle_finale_back",
    "handle_finale_entry",
]
