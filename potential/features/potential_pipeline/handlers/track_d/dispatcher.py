"""PotCard.DIF dispatch -- entry calendar vs sub-card.

Mirrors track_c/dispatcher.py. NOT a standalone router. Card handler calls
handle_dif_entry after the exclusivity guard.

Branch table:
- dif_phase is None / "injected" / "skipped" → enter_dif_ok_picker (calendar)
- dif_phase == "rescheduled" → render sub-dif
"""

from __future__ import annotations

import structlog
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from potential.features.potential_pipeline.render.sub_dif import (
    fire_and_forget_sub_dif_render,
)
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


async def handle_dif_entry(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    contact_id: int,
    card_fetcher: CardFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id
    msg_id = callback.message.message_id

    from potential.services.safe_fetch import safe_fetch_card

    card = await safe_fetch_card(
        card_fetcher,
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    if card is None:
        logger.info(
            "track_d_dispatch_contact_deleted_race",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return

    dif_phase = card.track_d.dif_phase

    if dif_phase != "rescheduled":
        from potential.features.potential_pipeline.handlers.track_d.dif_ok_picker import (  # noqa: E501
            enter_dif_ok_picker,
        )

        logger.info(
            "track_d_dispatch_picker",
            telegram_id=telegram_id,
            contact_id=contact_id,
            from_phase=dif_phase,
        )
        await enter_dif_ok_picker(
            callback,
            state,
            contact_id,
            card_fetcher=card_fetcher,
            from_main=True,
        )
        return

    logger.info(
        "track_d_dispatch_sub_dif",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )
    fire_and_forget_sub_dif_render(
        callback.bot,
        telegram_id,
        card=card,
        msg_id=msg_id,
    )


__all__ = ["handle_dif_entry"]
