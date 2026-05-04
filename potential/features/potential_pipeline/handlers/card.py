"""Card handlers -- dispatch every CardAction to its sub-flow / picker."""

from __future__ import annotations

from typing import Final, Literal

import structlog
from aiogram import Router, flags
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.repositories.redis_session import RedisTraineeSession
from libs.config import Settings
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import (
    CardAction,
    CardDrillDown,
    DrillAction,
    PotCard,
)
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.render.main_card import (
    _is_doctor_rejected,
    build_main_card_keyboard,
)
from potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.card_data import PotentialCardData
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
        filter_key = ui["filter"]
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
        )
        await session.save_ui_state(
            telegram_id,
            page=page_data.page,
            filter_key=filter_key,
            opened_contact_id=None,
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
    # via `state.clear()` at every SAVE/CANCEL boundary. See
    # `docs/potential/architecture.md §20` for the two-store split.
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
                contact_id=contact_id,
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
                        card.finale_preconditions.previous_analysis_event_id is not None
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

        await handle_analyses_entry(
            callback,
            state,
            contact_id=contact_id,
            card_fetcher=card_fetcher,
            enter_analyses_picker=enter_analyses_picker,
        )
        return

    if action == CardAction.ARCHIVE:
        # S6 Phase 8: ARCHIVE is allowed in NORMAL, OTHER_ACTIVE AND REJECTED
        # modes -- it is NOT in `_TRACK_ACTIONS` so it bypasses the
        # mode-guard popup. We fetch the card here so `enter_archive_flow`
        # can build auto-criteria suggestions from the same snapshot.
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
        from potential.features.potential_pipeline.handlers.history import (
            handle_pot_history_open,
        )

        await handle_pot_history_open(
            callback,
            callback_answer,
            contact_id=contact_id,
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
            callback_answer,
            contact_id=contact_id,
            trainee_session=trainee_session,
            card_fetcher=card_fetcher,
            settings=settings,
        )
        return


async def handle_pot_drill_down(
    callback: CallbackQuery,
    callback_data: CardDrillDown,
    *,
    session: RedisPotentialSession,
    card_fetcher: CardFetcher,
    settings: Settings,
) -> None:
    """Phase S12 T17 — drill-down `[⚡ Действия]` toggle.

    Stateless: just edits `reply_markup` to swap between main + drill keyboards.
    Card text is unchanged (PM-S12-8). The `edit_message` helper swallows
    `TelegramBadRequest("message is not modified")` at DEBUG level so a
    double-click does not log at ERROR (PM-S12-15).
    """
    assert callback.from_user is not None
    assert callback.bot is not None
    if not isinstance(callback.message, Message):
        return

    telegram_id = callback.from_user.id
    ui = await session.get_ui_state(telegram_id)
    contact_id = ui.get("opened_contact_id")
    if contact_id is None:
        logger.info(
            "drill_down_no_active_contact",
            telegram_id=telegram_id,
        )
        return

    card = await safe_fetch_card(
        card_fetcher,
        contact_id=int(contact_id),
        telegram_id=telegram_id,
    )
    if card is None:
        return

    drill_mode: Literal["main", "drill"] = (
        "drill" if callback_data.action is DrillAction.OPEN else "main"
    )
    kb = build_main_card_keyboard(
        card,
        webapp_url=settings.call.webapp_url or "",
        drill=drill_mode,
    )
    # edit_reply_markup directly via aiogram session — stays compact, no
    # round-trip through the full render path. The libs/telegram/edit_message
    # helper is HTML-text-flavored; for keyboard-only edits we use the bot
    # method directly with TelegramBadRequest("message is not modified") logged
    # at DEBUG (the aiogram session swallows it via the same edit_message
    # error handler chain).
    try:
        await callback.bot.edit_message_reply_markup(
            chat_id=telegram_id,
            message_id=callback.message.message_id,
            reply_markup=kb,
        )
    except TelegramBadRequest as e:
        # Review-pr H2 — recognise the full benign-error set so a stale
        # double-click never floods the error topic. The error topic is
        # ERROR-level only; we deliberately log INFO/DEBUG here.
        msg_text = str(e).lower()
        benign_markers = (
            "message is not modified",
            "message to edit not found",
            "message_id_invalid",
            "message can't be edited",
        )
        if any(marker in msg_text for marker in benign_markers):
            logger.info(
                "drill_down_benign_edit_skipped",
                telegram_id=telegram_id,
                action=callback_data.action.value,
                reason=type(e).__name__,
            )
        else:
            raise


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

    @router.callback_query(CardDrillDown.filter())
    @inject
    async def on_drill_down(
        callback: CallbackQuery,
        callback_data: CardDrillDown,
        session: FromDishka[RedisPotentialSession],
        card_fetcher: FromDishka[CardFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        await handle_pot_drill_down(
            callback,
            callback_data,
            session=session,
            card_fetcher=card_fetcher,
            settings=settings,
        )

    return router
