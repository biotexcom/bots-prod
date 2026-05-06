"""PotCard.ANALYSES dispatch for Track B.

Phase S15b: prepended (1) 5-fields anketa validation popup + (2) age-branched
program-choice screen for sur+donor program selection. Validation runs only
on EMPTY/CLOSED_* states (the entry path that proceeds to a fresh appointment
date). Existing ANALYSIS_ACTIVE / TREATMENT_ACTIVE branches are unchanged —
those carry their own state.

NOT a standalone router -- S2's `handle_pot_card_action` (in
`handlers/card.py`) calls `handle_analyses_entry` when `action ==
ANALYSES` (same first-handler-wins rationale as Track A's dispatcher).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import structlog
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer

from potential.features.potential_pipeline.render.sub_analyses_result import (
    render_sub_analyses_result as _render_sub_analyses_result_default,
)
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    render_sub_analyses_waiting as _render_sub_analyses_waiting_default,
)
from potential.features.potential_pipeline.render.sub_donor_verdict import (
    render_sub_donor_verdict as _render_sub_donor_verdict_default,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    render_sub_treatment as _render_sub_treatment_default,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.enums import ProgramType, TrackStateKind
from potential.services.protocols import CardFetcher, ProgramTypeSetter

logger = structlog.get_logger(__name__)


# Function type for the picker entry -- imported lazily from analyses_picker
# to avoid a circular import.
EnterAnalysesPicker = Callable[[CallbackQuery, FSMContext, int, bool], Awaitable[None]]
EnterProgramChoice = Callable[[CallbackQuery, FSMContext, int], Awaitable[None]]


_REQUIRED_FIELDS: tuple[str, ...] = (
    "age",
    "height",
    "weight",
    "children_count",
    "cesarean_count",
)
_DONOR_AGE_MAX_INCLUSIVE: int = 31
# Track-B states for which validation + program-choice gating applies.
_PRE_PICKER_KINDS: frozenset[TrackStateKind] = frozenset(
    {
        TrackStateKind.EMPTY,
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    }
)


async def handle_analyses_entry(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    contact_id: int,
    callback_answer: CallbackAnswer,
    card_fetcher: CardFetcher,
    enter_analyses_picker: EnterAnalysesPicker,
    enter_program_choice: EnterProgramChoice,
    program_type_setter: ProgramTypeSetter,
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
    render_sub_donor_verdict: Callable[
        ...,
        Awaitable[None],
    ] = _render_sub_donor_verdict_default,
) -> None:
    """Pure business-free dispatch: fetch card, branch on track_b.kind.

    `contact_id` is resolved by the caller (`handle_pot_card_action`) from
    `RedisPotentialSession.opened_contact_id`. Phase S10 dropped the local
    FSM read here.
    """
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
            "track_b_dispatch_contact_deleted_race",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return
    track_b = card.track_b
    msg_id = callback.message.message_id

    # S15b: front-door validation + program-choice gate. Only fires when the
    # trainee is starting a fresh appointment (EMPTY / CLOSED_*). Active
    # branches keep their existing state-specific render path.
    if track_b.kind in _PRE_PICKER_KINDS:
        contact = card.contact
        missing = [f for f in _REQUIRED_FIELDS if getattr(contact, f, None) is None]
        if missing:
            logger.info(
                "track_b_validation_popup",
                telegram_id=telegram_id,
                contact_id=contact_id,
                missing=missing,
            )
            callback_answer.text = MainCardTemplates.popup_validation_required()
            return

        if contact.program_type is None:
            if contact.age is not None and contact.age <= _DONOR_AGE_MAX_INCLUSIVE:
                logger.info(
                    "track_b_dispatch_program_choice",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                    age=contact.age,
                )
                await enter_program_choice(callback, state, contact_id)
                return
            # Age > 31: implicit surrogate, write once, then picker.
            await program_type_setter.set_program_type(
                contact_id=contact_id,
                telegram_id=telegram_id,
                program_type=ProgramType.SURROGATE.value,
            )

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
                card=card,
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
            card=card,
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
            card=card,
            state=track_b,
            msg_id=msg_id,
        )
        return

    if track_b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
        logger.info(
            "track_b_dispatch_sub_donor_verdict",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        await render_sub_donor_verdict(
            callback.bot,
            telegram_id,
            card=card,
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
