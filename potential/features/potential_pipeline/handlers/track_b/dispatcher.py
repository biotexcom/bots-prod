"""PotCard.ANALYSES dispatch for Track B.

Picks the appropriate UI surface (DatePicker for EMPTY/CLOSED states,
sub-analyses-waiting for ANALYSIS_ACTIVE before submit,
sub-analyses-result for ANALYSIS_ACTIVE after submit,
sub-treatment for TREATMENT_ACTIVE).

NOT a standalone router -- S2's `handle_pot_card_action` (in
`handlers/card.py`) calls `handle_analyses_entry` when `action ==
ANALYSES` (same first-handler-wins rationale as Track A's dispatcher).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import structlog
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from potential.features.potential_pipeline.render.sub_analyses_result import (
    render_sub_analyses_result as _render_sub_analyses_result_default,
)
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    render_sub_analyses_waiting as _render_sub_analyses_waiting_default,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    render_sub_treatment as _render_sub_treatment_default,
)
from potential.models.enums import TrackStateKind
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


# Function type for the picker entry -- imported lazily from analyses_picker
# to avoid a circular import.
EnterAnalysesPicker = Callable[[CallbackQuery, FSMContext, int, bool], Awaitable[None]]


async def handle_analyses_entry(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
    enter_analyses_picker: EnterAnalysesPicker,
    render_sub_analyses_waiting: Callable[
        ...,
        Awaitable[None],
    ] = _render_sub_analyses_waiting_default,
    render_sub_analyses_result: Callable[
        ...,
        Awaitable[None],
    ] = _render_sub_analyses_result_default,
    render_sub_treatment: Callable[
        ...,
        Awaitable[None],
    ] = _render_sub_treatment_default,
) -> None:
    """Pure business-free dispatch: fetch card, branch on track_b.kind."""
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id
    data = await state.get_data()
    contact_id_raw = data.get("contact_id")
    if contact_id_raw is None:
        logger.warning("track_b_dispatch_no_contact_id", telegram_id=telegram_id)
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
            "track_b_dispatch_contact_deleted_race",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return
    track_b = card.track_b
    msg_id = callback.message.message_id

    if track_b.kind in (
        TrackStateKind.EMPTY,
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    ):
        logger.info(
            "track_b_dispatch_picker",
            telegram_id=telegram_id,
            contact_id=contact_id,
            from_kind=track_b.kind.value,
        )
        await enter_analyses_picker(callback, state, contact_id, False)
        return

    if track_b.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if track_b.submitted_at is not None:
            logger.info(
                "track_b_dispatch_sub_analyses_result",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            await render_sub_analyses_result(
                callback.bot,
                telegram_id,
                contact=card.contact,
                state=track_b,
                msg_id=msg_id,
            )
            return
        logger.info(
            "track_b_dispatch_sub_analyses_waiting",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        await render_sub_analyses_waiting(
            callback.bot,
            telegram_id,
            contact=card.contact,
            state=track_b,
            msg_id=msg_id,
        )
        return

    if track_b.kind == TrackStateKind.TREATMENT_ACTIVE:
        logger.info(
            "track_b_dispatch_sub_treatment",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        await render_sub_treatment(
            callback.bot,
            telegram_id,
            contact=card.contact,
            state=track_b,
            msg_id=msg_id,
        )
        return

    logger.warning(
        "track_b_dispatch_unknown_kind",
        telegram_id=telegram_id,
        contact_id=contact_id,
        kind=track_b.kind.value,
    )
