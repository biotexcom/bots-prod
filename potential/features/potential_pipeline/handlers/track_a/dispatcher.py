"""PotCard.PERIOD dispatch -- picks DatePicker entry vs sub-card render
based on the current track_a period_kind / coke_kind.

NOT a standalone router. S2's `handle_pot_card_action` (in
`handlers/card.py`) calls `handle_period_entry` when `action == PERIOD`,
because registering a sibling router on `PotCard.filter(F.action ==
CardAction.PERIOD)` would be consumed by S2's broader `PotCard.filter()`
handler first (aiogram "first handler wins" rule).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import structlog
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from potential.features.potential_pipeline.render.sub_coke import (
    fire_and_forget_sub_coke_render,
)
from potential.features.potential_pipeline.render.sub_period import (
    fire_and_forget_sub_period_render,
)
from potential.models.period_enums import CokeKind, PeriodKind
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


EnterPeriodPicker = Callable[..., Awaitable[None]]
EnterCokePicker = Callable[..., Awaitable[None]]


async def handle_period_entry(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    contact_id: int,
    card_fetcher: CardFetcher,
    enter_period_picker: EnterPeriodPicker,
    enter_coke_picker: EnterCokePicker,
) -> None:
    """Pure business-free dispatch: fetch card, branch on period_kind/coke_kind."""
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id

    from potential.services.safe_fetch import safe_fetch_card

    card = await safe_fetch_card(
        card_fetcher,
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    if card is None:
        logger.info(
            "track_a_dispatch_contact_deleted_race",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return
    track_a = card.track_a
    msg_id = callback.message.message_id

    if (
        track_a.period_kind == PeriodKind.EMPTY
        or track_a.period_kind == PeriodKind.CANCELLED
        or track_a.coke_kind in (CokeKind.FINISHED, CokeKind.STOPPED)
    ):
        logger.info(
            "track_a_dispatch_picker",
            telegram_id=telegram_id,
            contact_id=contact_id,
            from_period_kind=track_a.period_kind.value,
            from_coke_kind=track_a.coke_kind.value,
        )
        await enter_period_picker(
            callback,
            state,
            contact_id,
            card_fetcher=card_fetcher,
        )
        return

    if track_a.period_kind == PeriodKind.WAITING:
        logger.info(
            "track_a_dispatch_sub_period",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        fire_and_forget_sub_period_render(
            callback.bot,
            telegram_id,
            card=card,
            state=track_a,
            msg_id=msg_id,
        )
        return

    if (
        track_a.period_kind == PeriodKind.STARTED
        and track_a.coke_kind == CokeKind.EMPTY
    ):
        logger.info(
            "track_a_dispatch_coke_picker",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        await enter_coke_picker(
            callback,
            state,
            contact_id,
            card_fetcher=card_fetcher,
        )
        return

    if track_a.coke_kind == CokeKind.ACTIVE:
        logger.info(
            "track_a_dispatch_sub_coke",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        fire_and_forget_sub_coke_render(
            callback.bot,
            telegram_id,
            card=card,
            state=track_a,
            msg_id=msg_id,
        )
        return

    logger.warning(
        "track_a_dispatch_unknown_kind",
        telegram_id=telegram_id,
        contact_id=contact_id,
        period_kind=track_a.period_kind.value,
        coke_kind=track_a.coke_kind.value,
    )
