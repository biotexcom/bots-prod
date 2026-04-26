"""PotCard.PERIOD dispatch -- picks DatePicker entry vs sub-card render
based on the current `track_a.kind` (per period-flow.md "Точка входа").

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
    render_sub_coke as _render_sub_coke_default,
)
from potential.features.potential_pipeline.render.sub_period import (
    render_sub_period as _render_sub_period_default,
)
from potential.models.enums import TrackStateKind
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


# Function type for the picker entry -- imported lazily from
# period_waiting_picker to avoid a circular import.
EnterPeriodPicker = Callable[[CallbackQuery, FSMContext, int], Awaitable[None]]


async def handle_period_entry(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
    enter_period_picker: EnterPeriodPicker,
    render_sub_period: Callable[..., Awaitable[None]] = _render_sub_period_default,
    render_sub_coke: Callable[..., Awaitable[None]] = _render_sub_coke_default,
) -> None:
    """Pure business-free dispatch: fetch card, branch on track_a.kind."""
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id
    data = await state.get_data()
    contact_id_raw = data.get("contact_id")
    if contact_id_raw is None:
        logger.warning(
            "track_a_dispatch_no_contact_id",
            telegram_id=telegram_id,
        )
        return
    contact_id = int(contact_id_raw)

    from potential.features.potential_pipeline.handlers._safe_fetch import (
        safe_fetch_card,
    )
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

    if track_a.kind in (
        TrackStateKind.EMPTY,
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    ):
        logger.info(
            "track_a_dispatch_picker",
            telegram_id=telegram_id,
            contact_id=contact_id,
            from_kind=track_a.kind.value,
        )
        await enter_period_picker(callback, state, contact_id)
        return

    if track_a.kind == TrackStateKind.WAITING_PERIOD:
        logger.info(
            "track_a_dispatch_sub_period",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        await render_sub_period(
            callback.bot,
            telegram_id,
            contact=card.contact,
            state=track_a,
            msg_id=msg_id,
        )
        return

    if track_a.kind == TrackStateKind.COKE_ACTIVE:
        logger.info(
            "track_a_dispatch_sub_coke",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        await render_sub_coke(
            callback.bot,
            telegram_id,
            contact=card.contact,
            state=track_a,
            msg_id=msg_id,
        )
        return

    logger.warning(
        "track_a_dispatch_unknown_kind",
        telegram_id=telegram_id,
        contact_id=contact_id,
        kind=track_a.kind.value,
    )
