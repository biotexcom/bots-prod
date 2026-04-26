"""Card handlers -- BACK_TO_LIST wires list render, 7 disabled actions popup."""

from __future__ import annotations

from typing import Final

import structlog
from aiogram import Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.repositories.redis_session import RedisTraineeSession
from libs.config import Settings
from libs.i18n import _lang_var
from potential.common.popup import popup_if
from potential.features.potential_pipeline.callbacks import (
    CardAction,
    PotCard,
)
from potential.features.potential_pipeline.handlers._safe_fetch import safe_fetch_card
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import (
    CardFetcher,
    HistoryFetcher,
    ListPageFetcher,
)

logger = structlog.get_logger(__name__)

# PERIOD removed in S4, ANALYSES removed in S5, FINAL removed in S6.6,
# ARCHIVE removed in S6.8, OTHER removed in S6.3-4, RETURN_TO_QUEUE removed
# in S6.9 (all dispatched via handlers below). HISTORY remains a stub
# until S7.
_DISABLED_ACTIONS: frozenset[CardAction] = frozenset(
    {
        CardAction.HISTORY,
    }
)

# Track-action callbacks that need a Mode-guard popup when card.mode is final.
_TRACK_ACTIONS: frozenset[CardAction] = frozenset(
    {
        CardAction.PERIOD,
        CardAction.ANALYSES,
        CardAction.OTHER,
        CardAction.FINAL,
    }
)

# S6 Phase 2: Track-state kinds that mean "track is finished, no longer active".
# `_is_track_active` returns False for EMPTY and any closed kind.
_CLOSED_KINDS: Final[frozenset[TrackStateKind]] = frozenset(
    {
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    }
)


def _is_track_active(
    track: PeriodTrackState | AnalysisTrackState | OtherTrackState,
) -> bool:
    """True iff the track is in an in-progress (non-empty, non-closed) state.

    Used by the exclusivity popups: if either Track A or Track B is active,
    Track C [💭 Другое] is blocked; if Track C is OTHER_ACTIVE, Tracks A/B
    are blocked.
    """
    return track.kind != TrackStateKind.EMPTY and track.kind not in _CLOSED_KINDS


def _mode_guard_popup_text(mode: CardMode) -> str | None:
    """Return popup text if the current card.mode forbids track actions.

    Mode 3 / 4 / 5 all forbid clicks on PERIOD/ANALYSES/OTHER/FINAL.
    """
    if mode == CardMode.REJECTED:
        return MainCardTemplates.popup_rejected_no_tracks()
    if mode == CardMode.IN_PROGRAM:
        return MainCardTemplates.popup_in_program()
    if mode == CardMode.NOT_JOINED:
        return MainCardTemplates.popup_not_joined()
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
    history_fetcher: HistoryFetcher,
    settings: Settings,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id
    action = callback_data.action

    if action == CardAction.BACK_TO_LIST:
        ui = await session.get_ui_state(telegram_id)
        page = ui["page"] or 1
        await state.clear()
        msg_id = await trainee_session.get_main_msg_id(telegram_id)
        if msg_id is None:
            logger.warning("pot_back_no_msg_id", telegram_id=telegram_id)
            return
        page_data = await list_fetcher.fetch_page(
            telegram_id,
            filter_=None,
            page=page,
        )
        await session.save_ui_state(
            telegram_id,
            page=page,
            filter_key=ui["filter"],
            opened_contact_id=None,
        )
        fire_and_forget_list_render(
            callback.bot,
            telegram_id,
            page_data,
            msg_id=msg_id,
        )
        return

    # Mode-guard + exclusivity popups -- a cached pre-Mode-3 keyboard could
    # surface track-action clicks after the card moved to a final mode (mode
    # guard); the same fetched card is reused for the Track C exclusivity
    # rules (OTHER vs A/B). Single fetch per click per handlers.md §35.
    if action in _TRACK_ACTIONS:
        data = await state.get_data()
        contact_id_raw = data.get("contact_id")
        if contact_id_raw is not None:
            contact_id = int(contact_id_raw)
            card = await safe_fetch_card(
                card_fetcher,
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            if card is None:
                callback_answer.text = MainCardTemplates.popup_contact_not_found()
                return
            popup_text = _mode_guard_popup_text(card.mode)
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

            # S6 Phase 2 exclusivity: clicking [💭 Другое] while Track A or
            # Track B is active blocks with a popup. Trainee must close the
            # active track first.
            if action == CardAction.OTHER and (
                _is_track_active(card.track_a) or _is_track_active(card.track_b)
            ):
                logger.info(
                    "other_blocked_popup_shown",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                    track_a_kind=card.track_a.kind.value,
                    track_b_kind=card.track_b.kind.value,
                )
                callback_answer.text = (
                    MainCardTemplates.popup_other_blocked_by_active_tracks()
                )
                return

            # S6 Phase 2 exclusivity: clicking [⏳ Месячные] or [🧪 Анализы]
            # while Track C is OTHER_ACTIVE blocks with a popup. Trainee must
            # close "Другое" first.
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

            # S6 Phase 3-4: OTHER passed mode + exclusivity guards -> real
            # dispatch into Track C compound flow / sub-card. Lazy imports
            # avoid loading Track C modules unless OTHER clicked.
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
                    card_fetcher=card_fetcher,
                    enter_other_flow=enter_other_flow,
                )
                return

            # S6 Phase 6: FINAL dispatcher. Branch on
            # `card.finale_preconditions.met`:
            #   - met=False -> bilingual popup, no edit.
            #   - met=True  -> render the finale sub-card (3 buttons).
            # We reuse the already-fetched `card` (handlers.md §35 — single
            # fetch per click) instead of calling card_fetcher again.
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
                    callback_answer.text = (
                        MainCardTemplates.popup_finale_preconditions_not_met()
                    )
                    logger.info(
                        "finale_preconditions_not_met_popup_shown",
                        telegram_id=telegram_id,
                        contact_id=contact_id,
                        has_coke=(
                            card.finale_preconditions.previous_coke_event_id is not None
                        ),
                        has_analysis_ok=(
                            card.finale_preconditions.previous_analysis_event_id
                            is not None
                        ),
                    )
                    return
                # Lazy import: keeps card.py module-import cheap for non-FINAL clicks.
                from potential.features.potential_pipeline.render.sub_finale import (
                    fire_and_forget_sub_finale_render,
                )

                fire_and_forget_sub_finale_render(
                    callback.bot,
                    telegram_id,
                    card,
                    msg_id=msg_id,
                )
                logger.info(
                    "finale_sub_card_rendered",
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

        await handle_analyses_entry(
            callback,
            state,
            card_fetcher=card_fetcher,
            enter_analyses_picker=enter_analyses_picker,
        )
        return

    if action == CardAction.ARCHIVE:
        # S6 Phase 8: ARCHIVE is allowed in NORMAL, OTHER_ACTIVE AND REJECTED
        # modes -- it is NOT in `_TRACK_ACTIONS` so it bypasses the
        # mode-guard popup. We fetch the card here (separate fetch from the
        # _TRACK_ACTIONS block above) so `enter_archive_flow` can build
        # auto-criteria suggestions + doctor-reject reuse from the same
        # snapshot the trainee is currently looking at.
        data = await state.get_data()
        contact_id_raw = data.get("contact_id")
        if contact_id_raw is None:
            logger.warning(
                "archive_dispatch_no_contact_id_in_fsm",
                telegram_id=telegram_id,
            )
            return
        contact_id = int(contact_id_raw)
        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            callback_answer.text = MainCardTemplates.popup_contact_not_found()
            return
        # Lazy import: keeps card.py module-import cheap when ARCHIVE not clicked.
        from potential.features.potential_pipeline.handlers.archive.archive_flow import (  # noqa: E501
            enter_archive_flow,
        )

        await enter_archive_flow(callback, state, card=card)
        return

    if action == CardAction.RETURN_TO_QUEUE:
        # S6 Phase 9: [↩️ В обзвон] is allowed in NORMAL, OTHER_ACTIVE,
        # IN_PROGRAM, NOT_JOINED modes. REJECTED is the ONE forbidden mode
        # per `callback-flow.md` §"Правила" -- if the doctor rejected the
        # candidate, return-to-queue is blocked (archive-only path).
        data = await state.get_data()
        contact_id_raw = data.get("contact_id")
        if contact_id_raw is None:
            logger.warning(
                "return_to_queue_dispatch_no_contact_id_in_fsm",
                telegram_id=telegram_id,
            )
            return
        contact_id = int(contact_id_raw)
        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            callback_answer.text = MainCardTemplates.popup_contact_not_found()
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

        await enter_return_flow(
            callback,
            state,
            contact_id,
            history_events=card.events,
            lang=_lang_var.get(),
        )
        return

    if action == CardAction.HISTORY:
        # Lazy import to keep card.py module-import cheap when HISTORY not clicked.
        from potential.features.potential_pipeline.handlers.history import (
            handle_pot_history_open,
        )

        await handle_pot_history_open(
            callback,
            callback_answer,
            trainee_session=trainee_session,
            history_fetcher=history_fetcher,
        )
        return

    if action == CardAction.HISTORY_BACK:
        from potential.features.potential_pipeline.handlers.history import (
            handle_pot_history_back,
        )

        await handle_pot_history_back(
            callback,
            trainee_session=trainee_session,
            card_fetcher=card_fetcher,
            settings=settings,
        )
        return

    # Disabled card action -> dev popup.
    popup_if(
        callback_answer,
        condition=action in _DISABLED_ACTIONS,
        text=MainCardTemplates.popup_feature_in_development(),
    )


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
        history_fetcher: FromDishka[HistoryFetcher],
        settings: FromDishka[Settings],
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
            history_fetcher=history_fetcher,
            settings=settings,
        )

    return router
