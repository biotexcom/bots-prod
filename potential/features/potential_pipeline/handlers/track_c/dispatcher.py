"""PotCard.OTHER dispatch -- enter Track C compound flow vs render sub-card.

Mirrors `track_a/dispatcher.py` shape. NOT a standalone router. The card
handler in `handlers/card.py` calls `handle_other_entry` after the
exclusivity guard (track A/B not active, mode is NORMAL/OTHER_ACTIVE).

Branch table (`other-flow.md`):
- EMPTY / CLOSED_SUCCESS / CLOSED_NEGATIVE -> `enter_other_flow` (compound).
- OTHER_ACTIVE -> render sub-other.
- Anything else -> warning log (defensive, shouldn't happen given the
  exclusivity guard upstream).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import structlog
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from potential.features.potential_pipeline.render.sub_other import (
    render_sub_other as _render_sub_other_default,
)
from potential.models.enums import TrackStateKind
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


# Function type for the picker entry -- imported lazily from
# other_text_flow to avoid a circular import.
EnterOtherFlow = Callable[[CallbackQuery, FSMContext, int], Awaitable[None]]


async def handle_other_entry(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
    enter_other_flow: EnterOtherFlow,
    render_sub_other: Callable[..., Awaitable[None]] = _render_sub_other_default,
) -> None:
    """Pure business-free dispatch: fetch card, branch on `track_c.kind`."""
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id
    data = await state.get_data()
    contact_id_raw = data.get("contact_id")
    if contact_id_raw is None:
        logger.warning(
            "track_c_dispatch_no_contact_id",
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
            "track_c_dispatch_contact_deleted_race",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return
    track_c = card.track_c
    msg_id = callback.message.message_id

    if track_c.kind in (
        TrackStateKind.EMPTY,
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    ):
        logger.info(
            "track_c_dispatch_picker",
            telegram_id=telegram_id,
            contact_id=contact_id,
            from_kind=track_c.kind.value,
        )
        await enter_other_flow(callback, state, contact_id)
        return

    if track_c.kind == TrackStateKind.OTHER_ACTIVE:
        logger.info(
            "track_c_dispatch_sub_other",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        await render_sub_other(
            callback.bot,
            telegram_id,
            contact_id=card.contact.id,
            contact_name=card.contact.name or "",
            state=track_c,
            msg_id=msg_id,
        )
        return

    logger.warning(
        "track_c_dispatch_unknown_kind",
        telegram_id=telegram_id,
        contact_id=contact_id,
        kind=track_c.kind.value,
    )


__all__ = ["EnterOtherFlow", "handle_other_entry"]
