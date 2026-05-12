"""Card handlers -- dispatch every CardAction to its sub-flow / picker."""

from __future__ import annotations

import structlog
from aiogram import Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.callbacks import (
    CardAction,
    PotCard,
)
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.render.main_card import (
    _is_doctor_rejected,
    _is_track_abc_active,
    analyses_blocked_reason,
    is_any_track_active,
    is_track_d_active,
)
from potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import (
    CardFetcher,
    ListPageFetcher,
    ProgramTypeSetter,
)
from potential.services.safe_fetch import safe_fetch_card
from potential.services.track_state.filter_migration import parse_filter_or_default

logger = structlog.get_logger(__name__)

# Track-action callbacks that need a Mode-guard popup when card.mode is final.
_TRACK_ACTIONS: frozenset[CardAction] = frozenset(
    {
        CardAction.PERIOD,
        CardAction.ANALYSES,
        CardAction.OTHER,
        CardAction.FINAL,
        CardAction.DIF,
    }
)


def _mode_guard_popup_text(card: PotentialCardData) -> str | None:
    """Return popup text if the card's track-state forbids track actions.

    S14 Phase 5:
    - Doctor-rejected card → `popup_track_blocked_rejected` (Rule 1).
      Detected via track-state (Track B `CLOSED_NEGATIVE` substage
      `doctor_1st`) — survives the `CardMode.REJECTED` enum value's
      eventual deletion.
    - IN_PROGRAM / NOT_JOINED guards retired in Tasks 5.3 / 5.4: the
      contact filters out of the active list once finalized, so a
      stale-keyboard click on those modes is unreachable.
    """
    if _is_doctor_rejected(card):
        return MainCardTemplates.popup_track_blocked_rejected()
    return None


async def handle_pot_card_action(
    callback: CallbackQuery,
    callback_data: PotCard,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    list_fetcher: ListPageFetcher,
    card_fetcher: CardFetcher,
    program_type_setter: ProgramTypeSetter,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id
    action = callback_data.action

    if action == CardAction.BACK_TO_LIST:
        ui = await session.get_ui_state(telegram_id)
        page = ui["page"] or 1
        filter_key = ui["filter"]
        search_query = ui["search_query"]
        active_filter = parse_filter_or_default(filter_key)
        await state.clear()
        msg_id = await trainee_session.get_main_msg_id(telegram_id)
        if msg_id is None:
            logger.warning("pot_back_no_msg_id", telegram_id=telegram_id)
            return
        page_data = await list_fetcher.fetch_page(
            telegram_id,
            filter_=active_filter,
            page=page,
            search_query=search_query,
        )
        await session.save_ui_state(
            telegram_id,
            page=page_data.page,
            filter_key=filter_key,
            opened_contact_id=None,
            search_query=search_query,
            sub_filter=None,
        )
        fire_and_forget_list_render(
            callback.bot,
            telegram_id,
            page_data,
            msg_id=msg_id,
        )
        return

    # S10: every non-BACK_TO_LIST action needs the contact the trainee is
    # viewing. Sourced from RedisPotentialSession (set on PotListOpen,
    # cleared on BACK_TO_LIST) instead of FSM, which compound flows wipe
    # via `state.clear()` at every SAVE/CANCEL boundary. Two-store split
    # is locked in by `tests/.../handlers/test_card_no_fsm_read.py`.
    ui_state = await session.get_ui_state(telegram_id)
    contact_id = ui_state["opened_contact_id"]
    if contact_id is None:
        logger.warning(
            "pot_card_action_no_opened_contact",
            telegram_id=telegram_id,
            action=action.value,
        )
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return

    # Mode-guard + exclusivity popups -- a cached pre-Mode-3 keyboard could
    # surface track-action clicks after the card moved to a final mode (mode
    # guard); the same fetched card is reused for the Track C exclusivity
    # rules (OTHER vs A/B). Single fetch per click per handlers.md §35.
    if action in _TRACK_ACTIONS:
        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            callback_answer.text = MainCardTemplates.popup_contact_not_found()
            return
        popup_text = _mode_guard_popup_text(card)
        if popup_text is not None:
            logger.info(
                "mode_guard_popup",
                telegram_id=telegram_id,
                contact_id=contact_id,
                mode=card.mode.value,
                action=action.value,
            )
            callback_answer.text = popup_text
            return

        # Exclusivity: Другое blocked while Track A, B, or D is active.
        if action == CardAction.OTHER and (
            _is_track_abc_active(card.track_a)
            or _is_track_abc_active(card.track_b)
            or is_track_d_active(card)
        ):
            logger.info(
                "other_blocked_popup_shown",
                telegram_id=telegram_id,
                contact_id=contact_id,
                track_a_kind=card.track_a.kind.value,
                track_b_kind=card.track_b.kind.value,
                track_d_active=is_track_d_active(card),
            )
            callback_answer.text = (
                MainCardTemplates.popup_other_blocked_by_active_tracks()
            )
            return

        # Exclusivity: Месячные / Анализы blocked while Track C is active.
        if (
            action in {CardAction.PERIOD, CardAction.ANALYSES}
            and card.track_c.kind == TrackStateKind.OTHER_ACTIVE
        ):
            logger.info(
                "track_blocked_by_other_popup_shown",
                telegram_id=telegram_id,
                contact_id=contact_id,
                clicked_action=action.value,
            )
            callback_answer.text = MainCardTemplates.popup_track_blocked_by_other()
            return

        if action == CardAction.ANALYSES:
            blocked = analyses_blocked_reason(card)
            if blocked == "no_coke":
                logger.info(
                    "analyses_blocked_no_coke",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                )
                callback_answer.text = MainCardTemplates.popup_analyses_no_coke()
                return
            if blocked == "too_early":
                logger.info(
                    "analyses_blocked_coke_too_early",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                    coke_day=card.track_a.coke_day,
                )
                callback_answer.text = MainCardTemplates.popup_analyses_coke_too_early()
                return

        if action == CardAction.OTHER:
            from potential.features.potential_pipeline.handlers.track_c.dispatcher import (  # noqa: E501
                handle_other_entry,
            )
            from potential.features.potential_pipeline.handlers.track_c.other_text_flow import (  # noqa: E501
                enter_other_flow,
            )

            await handle_other_entry(
                callback,
                state,
                contact_id=contact_id,
                card_fetcher=card_fetcher,
                enter_other_flow=enter_other_flow,
            )
            return

        if (
            action in {CardAction.DIF, CardAction.FINAL}
            and card.track_c.kind == TrackStateKind.OTHER_ACTIVE
        ):
            logger.info(
                "track_d_blocked_by_other_popup_shown",
                telegram_id=telegram_id,
                contact_id=contact_id,
                clicked_action=action.value,
            )
            callback_answer.text = MainCardTemplates.popup_track_blocked_by_other()
            return

        if action == CardAction.DIF:
            msg_id = callback.message.message_id if callback.message else None
            if msg_id is None:
                logger.warning(
                    "dif_dispatch_no_message",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                )
                return
            if not card.finale_preconditions.met:
                callback_answer.text = MainCardTemplates.popup_coke_day_not_reached()
                logger.info(
                    "dif_coke_day_not_reached_popup",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                )
                return
            from potential.features.potential_pipeline.render.sub_dif import (
                fire_and_forget_sub_dif_render,
            )

            fire_and_forget_sub_dif_render(
                callback.bot,
                telegram_id,
                card=card,
                msg_id=msg_id,
            )
            logger.info(
                "sub_dif_rendered",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        # S16c: FINAL dispatch — render sub_final_new sub-card.
        if action == CardAction.FINAL:
            msg_id = callback.message.message_id if callback.message else None
            if msg_id is None:
                logger.warning(
                    "finale_dispatch_no_message",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                )
                return
            if not card.finale_preconditions.met:
                callback_answer.text = MainCardTemplates.popup_coke_day_not_reached()
                logger.info(
                    "finale_coke_day_not_reached_popup",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                )
                return
            from potential.features.potential_pipeline.render.sub_final_new import (
                fire_and_forget_sub_final_new_render,
            )

            fire_and_forget_sub_final_new_render(
                callback.bot,
                telegram_id,
                card=card,
                msg_id=msg_id,
            )
            logger.info(
                "sub_final_new_rendered",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

    if action == CardAction.PERIOD:
        # Lazy imports avoid loading Track A flow modules unless PERIOD clicked.
        from potential.features.potential_pipeline.handlers.track_a.dispatcher import (
            handle_period_entry,
        )
        from potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (  # noqa: E501
            enter_period_picker,
        )

        await handle_period_entry(
            callback,
            state,
            contact_id=contact_id,
            card_fetcher=card_fetcher,
            enter_period_picker=enter_period_picker,
        )
        return

    if action == CardAction.ANALYSES:
        # Lazy imports avoid loading Track B flow modules unless ANALYSES clicked.
        from potential.features.potential_pipeline.handlers.track_b.analyses_picker import (  # noqa: E501
            enter_analyses_picker,
        )
        from potential.features.potential_pipeline.handlers.track_b.dispatcher import (
            handle_analyses_entry,
        )
        from potential.features.potential_pipeline.handlers.track_b.program_choice import (  # noqa: E501
            enter_program_choice,
        )

        await handle_analyses_entry(
            callback,
            state,
            contact_id=contact_id,
            callback_answer=callback_answer,
            card_fetcher=card_fetcher,
            enter_analyses_picker=enter_analyses_picker,
            enter_program_choice=enter_program_choice,
            program_type_setter=program_type_setter,
        )
        return

    if action == CardAction.ARCHIVE:
        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            callback_answer.text = MainCardTemplates.popup_contact_not_found()
            return
        if is_any_track_active(card):
            callback_answer.text = MainCardTemplates.popup_active_tracks_block_action()
            logger.info(
                "archive_blocked_active_tracks",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        from potential.features.potential_pipeline.handlers.archive.archive_flow import (  # noqa: E501
            enter_archive_flow,
        )

        await enter_archive_flow(callback, state, card=card)
        return

    if action == CardAction.RETURN_TO_QUEUE:
        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            callback_answer.text = MainCardTemplates.popup_contact_not_found()
            return
        if is_any_track_active(card):
            callback_answer.text = MainCardTemplates.popup_active_tracks_block_action()
            logger.info(
                "return_blocked_active_tracks",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        if card.mode == CardMode.REJECTED:
            callback_answer.text = CallbackFlowTemplates.popup_blocked_by_rejected()
            logger.info(
                "return_to_queue_blocked_by_rejected_mode",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        # Lazy import: keeps card.py module-import cheap when RETURN not clicked.
        from potential.features.potential_pipeline.handlers.callback.return_flow import (  # noqa: E501
            enter_return_flow,
        )

        await enter_return_flow(callback, state, card=card)
        return


def create_card_router() -> Router:
    router = Router(name="potential_pipeline_card")

    @router.callback_query(PotCard.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_card_action(
        callback: CallbackQuery,
        callback_data: PotCard,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        trainee_session: FromDishka[RedisTraineeSession],
        list_fetcher: FromDishka[ListPageFetcher],
        card_fetcher: FromDishka[CardFetcher],
        program_type_setter: FromDishka[ProgramTypeSetter],
    ) -> None:
        await handle_pot_card_action(
            callback,
            callback_data,
            callback_answer,
            state,
            session=session,
            trainee_session=trainee_session,
            list_fetcher=list_fetcher,
            card_fetcher=card_fetcher,
            program_type_setter=program_type_setter,
        )

    return router
