"""Card handlers -- dispatch every CardAction to its sub-flow / picker."""

from __future__ import annotations

import structlog
from aiogram import F, Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from apps.call_bot.services.main_message_service import MainMessageService
from apps.potential.features.potential_pipeline.callbacks import (
    AGE_STOP_BLOCKED_ACTIONS,
    CardAction,
    PeriodMenuAction,
    PeriodMenuSub,
    PotCard,
)
from apps.potential.features.potential_pipeline.handlers.navigate_to_list import (
    fetch_list_preserving_ui,
)
from apps.potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    count_active_actions,
    is_any_track_active,
)
from apps.potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
    popup_for_cause,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import CardMode, TrackStateKind
from apps.potential.models.period_enums import CokeKind as _CK
from apps.potential.repositories.redis_potential_session import (
    SCREEN_CARD,
    SCREEN_SUBMENU_A,
    SCREEN_SUBMENU_B,
    RedisPotentialSession,
)
from apps.potential.services.program_age_block import (
    ConduitGates,
    GateCause,
    conduit_gates_for_card,
)
from apps.potential.services.protocols import (
    CardFetcher,
    ListPageFetcher,
)
from apps.potential.services.safe_fetch import safe_fetch_card
from libs.core.config import Settings
from libs.repositories.protocols import ManagerRoleReader

logger = structlog.get_logger(__name__)

# Track-action callbacks that need a Mode-guard popup when card.mode is final.
_TRACK_ACTIONS: frozenset[CardAction] = frozenset(
    {
        CardAction.PERIOD,
        CardAction.PERIOD_MENU,
        CardAction.ANALYSES,
        CardAction.ANALYSES_MENU,
        CardAction.OTHER,
        CardAction.FLIGHT,
        CardAction.DIF,
    }
)


def _stop_cause(gates: ConduitGates) -> GateCause:
    """Which full stop this is (f9 §4.8): the pre-entry one wears «до анализов»;
    every other stop shows «Врач отказал: {his words}» when the doctor's words
    were recorded, else the plain door text (`_full_stop_popup`)."""
    return "pre_entry_stop" if gates.dif_cause == "pre_entry_stop" else "rejected_stop"


def _full_stop_popup(card: PotentialCardData, gates: ConduitGates) -> str:
    """fix-5 F2-65: WHY this door is shut, in words the manager can act on.

    Routed by CAUSE, not by button: a pre-entry stop wears the shipped «до
    анализов»; a real doctor reject quotes the doctor's OWN motivation (a
    card-level read of the folded verdict — never a new event walk); a reject
    with no words recorded falls back to the plain «работа завершена»."""
    cause = _stop_cause(gates)
    if cause == "pre_entry_stop":
        # Its own shipped wording — «отказал ДО анализов» is a different fact.
        return popup_for_cause(cause, gate="dif")
    reason = card.doctor_1st.full_ru.strip()
    if reason:
        return MainCardTemplates.popup_door_doctor_refused(reason)
    return MainCardTemplates.popup_door_full_stop()


def _blocking_popup(card: PotentialCardData, action: CardAction) -> str | None:
    if card.mode is CardMode.AGE_STOP and action in AGE_STOP_BLOCKED_ACTIONS:
        # C11 (owner: only Архив alive) — every dispatch-shaped action pops.
        # fix-4 §4.6: the guard set is the ONE source of truth (== the paint).
        return MainCardTemplates.popup_door_age_surrogate()
    gates = conduit_gates_for_card(card)
    if gates.full_stop:
        # fix-5 F2-65 §1: the card keeps every button, so this is the NORMAL
        # press path for a closed action, not just a stale-keyboard edge.
        # manager_id + contact_id ride the contextvars (logging.md §3/§10).
        logger.info(
            "card_door_blocked",
            action=action.value,
            cause=_stop_cause(gates),
        )
        return _full_stop_popup(card, gates)
    if action == CardAction.OTHER:
        if count_active_actions(card) > 0:
            return MainCardTemplates.popup_close_actions_for_other()
        return None
    if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return MainCardTemplates.popup_close_other_first()
    return None


def dif_program_popup(card: PotentialCardData) -> str | None:
    """ф6 §4.4-5 / Clarify 12: the ДИФ gate popup — program AND verdict causes
    now flow from ConduitGates. The in-flight manage-exemption stays here: an
    already-active DIF sub-card (cancel/complete of a DIF scheduled before a
    program switch) stays reachable (fix-3 §4.5D)."""
    if card.track_d.dif_phase == "rescheduled":
        return None
    cause = conduit_gates_for_card(card).dif_cause
    if cause is None:
        return None
    return popup_for_cause(cause, gate="dif")


def flight_gate_cause(card: PotentialCardData) -> GateCause | None:
    """ф6 §4.4-5: the Вылет gate cause, or None when the flight is open. The
    in-flight flight (`flight_phase == "rescheduled"`) stays manageable."""
    if card.track_d.flight_phase == "rescheduled":
        return None
    return conduit_gates_for_card(card).flight_cause


async def handle_pot_card_back_to_list(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    main_msg: MainMessageService,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id
    msg_id, ui = await session.get_handler_state(telegram_id)
    await state.clear()
    if msg_id is None:
        logger.warning("pot_back_no_msg_id", telegram_id=telegram_id)
        return
    page_data = await fetch_list_preserving_ui(
        session,
        list_fetcher,
        telegram_id,
        ui,
    )
    fire_and_forget_list_render(
        callback.bot,
        telegram_id,
        page_data,
        msg_id=msg_id,
    )
    await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())
    logger.info("pot_card_back_to_list", telegram_id=telegram_id)


async def handle_pot_card_action(  # noqa: C901, PLR0912, PLR0915
    callback: CallbackQuery,
    callback_data: PotCard,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    card_fetcher: CardFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id
    action = callback_data.action

    # Every action here needs the opened contact. BACK_TO_LIST is handled
    # by a separate higher-priority router handler (on_back_to_list).
    # Contact sourced from RedisPotentialSession, not FSM (compound flows
    # wipe FSM via state.clear()). Drift-locked by test_card_no_fsm_read.py.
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

    if action in _TRACK_ACTIONS:
        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            callback_answer.text = MainCardTemplates.popup_contact_not_found()
            return
        popup_text = _blocking_popup(card, action)
        if popup_text is not None:
            logger.info(
                "action_blocked_popup",
                telegram_id=telegram_id,
                contact_id=contact_id,
                action=action.value,
            )
            callback_answer.text = popup_text
            return

        if action == CardAction.OTHER:
            from apps.potential.features.potential_pipeline.handlers.track_c.dispatcher import (  # noqa: E501
                handle_other_entry,
            )
            from apps.potential.features.potential_pipeline.handlers.track_c.other_text_flow import (  # noqa: E501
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

        if action == CardAction.DIF:
            popup = dif_program_popup(card)
            if popup is not None:
                logger.info(
                    "dif_blocked_by_program",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                )
                callback_answer.text = popup
                return
            from apps.potential.features.potential_pipeline.handlers.track_d.dispatcher import (  # noqa: E501
                handle_dif_entry,
            )

            await handle_dif_entry(
                callback,
                state,
                contact_id=contact_id,
                card_fetcher=card_fetcher,
            )
            return

        if action == CardAction.FLIGHT:
            cause = flight_gate_cause(card)
            if cause is not None:
                logger.info(
                    "action_blocked_popup",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                    action=action.value,
                    cause=cause,
                )
                callback_answer.text = popup_for_cause(cause, gate="flight")
                return
            msg_id = callback.message.message_id if callback.message else None
            if msg_id is None:
                logger.warning(
                    "flight_dispatch_no_message",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                )
                return
            if card.track_d.flight_phase != "rescheduled":
                from apps.potential.features.potential_pipeline.handlers.track_d.flight_entry_picker import (  # noqa: E501
                    enter_flight_entry_picker,
                )

                await enter_flight_entry_picker(
                    callback,
                    state,
                    contact_id,
                    card_fetcher=card_fetcher,
                )
                logger.info(
                    "flight_dispatch_entry_picker",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                )
                return
            from apps.potential.features.potential_pipeline.render.sub_final_new import (  # noqa: E501
                fire_and_forget_sub_final_new_render,
            )

            fire_and_forget_sub_final_new_render(
                callback.bot,
                telegram_id,
                card=card,
                msg_id=msg_id,
            )
            logger.info(
                "sub_flight_rendered",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

    if action == CardAction.PERIOD_MENU:
        from apps.potential.features.potential_pipeline.render.sub_track_a_menu import (
            fire_and_forget_sub_track_a_menu_render,
        )

        assert card is not None
        msg_id = callback.message.message_id if callback.message else None
        if msg_id is None:
            logger.warning(
                "period_menu_dispatch_no_message",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        await session.set_current_screen(telegram_id, SCREEN_SUBMENU_A)
        fire_and_forget_sub_track_a_menu_render(
            callback.bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
        )
        logger.info(
            "period_menu_render",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return

    if action == CardAction.ANALYSES_MENU:
        from apps.potential.features.potential_pipeline.render.main_card import (
            get_missing_anketa_fields,
        )
        from apps.potential.features.potential_pipeline.render.sub_track_b_menu import (
            fire_and_forget_sub_track_b_menu_render,
        )

        assert card is not None
        msg_id = callback.message.message_id if callback.message else None
        if msg_id is None:
            logger.warning(
                "analyses_menu_dispatch_no_message",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        missing = get_missing_anketa_fields(card.contact, has_phones=bool(card.phones))
        if missing:
            from apps.potential.features.potential_pipeline.templates.main_card import (
                MainCardTemplates as _MCT,
            )

            callback_answer.text = _MCT.popup_validation_required(missing)
            logger.info(
                "analyses_menu_validation_popup",
                telegram_id=telegram_id,
                contact_id=contact_id,
                missing=missing,
            )
            return

        await session.set_current_screen(telegram_id, SCREEN_SUBMENU_B)
        fire_and_forget_sub_track_b_menu_render(
            callback.bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
        )
        logger.info(
            "analyses_menu_render",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return

    if action == CardAction.PERIOD:
        # Lazy imports avoid loading Track A flow modules unless PERIOD clicked.
        from apps.potential.features.potential_pipeline.handlers.track_a.coke_start_picker import (  # noqa: E501
            enter_coke_picker,
        )
        from apps.potential.features.potential_pipeline.handlers.track_a.dispatcher import (  # noqa: E501
            handle_period_entry,
        )
        from apps.potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (  # noqa: E501
            enter_period_picker,
        )

        await handle_period_entry(
            callback,
            state,
            contact_id=contact_id,
            card_fetcher=card_fetcher,
            enter_period_picker=enter_period_picker,
            enter_coke_picker=enter_coke_picker,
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
        from apps.potential.features.potential_pipeline.handlers.archive.archive_flow import (  # noqa: E501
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
        if card.mode is CardMode.AGE_STOP:
            # fix-4 §4.6: red must behave red — В обзвон pops, never opens
            # the return flow (C11: only Архив moves a >40 girl). RETURN is
            # NOT in _TRACK_ACTIONS so it needs its OWN AGE_STOP check.
            callback_answer.text = MainCardTemplates.popup_door_age_surrogate()
            logger.info(
                "action_blocked_popup",
                telegram_id=telegram_id,
                contact_id=contact_id,
                action=action.value,
            )
            return
        gates = conduit_gates_for_card(card)
        if gates.full_stop:
            # fix-5 F2-65: ONE door text for every closed action — В обзвон is a
            # blocked button like any other, so it reads the same rule (norm 2).
            callback_answer.text = _full_stop_popup(card, gates)
            logger.info(
                "return_blocked_doctor_rejected",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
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
        from apps.potential.features.potential_pipeline.handlers.callback.return_flow import (  # noqa: E501
            enter_return_flow,
        )

        await enter_return_flow(callback, state, card=card)
        return


async def handle_transfer_screen(
    callback: CallbackQuery,
    *,
    session: RedisPotentialSession,
    card_fetcher: CardFetcher,
    manager_repo: ManagerRoleReader,
) -> None:
    # Extracted from the router closure (handlers-obzvon.md §28) so the AGE_STOP
    # behavioural sweep covers TRANSFER too (fix-4 §4.6). fix-5 changed the
    # body: toast-not-modal on the age door, and the full-stop door below.
    from apps.potential.features.potential_pipeline.handlers.transfer_flow import (
        show_transfer_screen,
    )

    assert callback.from_user is not None
    tid = callback.from_user.id
    ui = await session.get_ui_state(tid)
    contact_id = ui["opened_contact_id"]
    if contact_id is None:
        logger.warning("pot_transfer_no_opened_contact", telegram_id=tid)
        await callback.answer(
            MainCardTemplates.popup_session_expired(),
            show_alert=True,
        )
        return
    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=tid,
    )
    if card.mode is CardMode.AGE_STOP:
        # C11: Передать is blocked too — only Архив moves a >40 girl.
        # middleware.md §5 / norm 4: a blocked button gets a self-dismissing
        # TOAST, never a modal alert (owner ruling 2026-07-27).
        await callback.answer(
            MainCardTemplates.popup_door_age_surrogate(),
            show_alert=False,
        )
        return
    gates = conduit_gates_for_card(card)
    if gates.full_stop:
        # Post-work fix (F2-65): TRANSFER is in STOP_BLOCKED_ACTIONS — the red
        # paint and the guard must agree. This handler bypasses _blocking_popup
        # (own callback), so it needs the same full-stop door RETURN_TO_QUEUE
        # carries above; without it a doctor-rejected girl's red Передать
        # opened the real transfer screen.
        await callback.answer(_full_stop_popup(card, gates), show_alert=False)
        logger.info(
            "action_blocked_popup",
            telegram_id=tid,
            contact_id=contact_id,
            action=CardAction.TRANSFER.value,
        )
        return
    await show_transfer_screen(callback, card, manager_repo, tid)


def create_card_router() -> Router:  # noqa: C901
    router = Router(name="potential_pipeline_card")

    @router.callback_query(PotCard.filter(F.action == CardAction.TRANSFER))
    @inject
    async def on_transfer_screen(
        callback: CallbackQuery,
        session: FromDishka[RedisPotentialSession],
        card_fetcher: FromDishka[CardFetcher],
        manager_repo: FromDishka[ManagerRoleReader],
    ) -> None:
        await handle_transfer_screen(
            callback,
            session=session,
            card_fetcher=card_fetcher,
            manager_repo=manager_repo,
        )

    @router.callback_query(PotCard.filter(F.action == CardAction.BACK_TO_LIST))
    @inject
    async def on_back_to_list(
        callback: CallbackQuery,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
        main_msg: FromDishka[MainMessageService],
    ) -> None:
        await handle_pot_card_back_to_list(
            callback,
            state,
            session=session,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
        )

    @router.callback_query(PotCard.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_card_action(
        callback: CallbackQuery,
        callback_data: PotCard,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        await handle_pot_card_action(
            callback,
            callback_data,
            callback_answer,
            state,
            session=session,
            list_fetcher=list_fetcher,
            card_fetcher=card_fetcher,
        )

    @router.callback_query(PeriodMenuSub.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_period_menu_action(  # noqa: C901
        callback: CallbackQuery,
        callback_data: PeriodMenuSub,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        card_fetcher: FromDishka[CardFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        telegram_id = callback.from_user.id
        action = callback_data.action

        ui_state = await session.get_ui_state(telegram_id)
        contact_id = ui_state["opened_contact_id"]
        if contact_id is None:
            callback_answer.text = MainCardTemplates.popup_session_expired()
            return

        msg_id = callback.message.message_id if callback.message else None
        if msg_id is None:
            logger.warning(
                "period_menu_no_message",
                telegram_id=telegram_id,
                action=action.value,
            )
            return

        if action == PeriodMenuAction.BACK:
            await session.set_current_screen(telegram_id, SCREEN_CARD)
            card = await safe_fetch_card(
                card_fetcher,
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            if card is None:
                callback_answer.text = MainCardTemplates.popup_contact_not_found()
                return
            from apps.potential.features.potential_pipeline.render.main_card import (
                fire_and_forget_card_render,
            )

            fire_and_forget_card_render(
                callback.bot,
                telegram_id,
                card,
                msg_id=msg_id,
                webapp_url=settings.call.webapp_url,
            )
            return

        if action == PeriodMenuAction.PERIOD:
            from apps.potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (  # noqa: E501
                enter_period_picker,
            )
            from apps.potential.features.potential_pipeline.render.sub_period import (
                fire_and_forget_sub_period_render,
            )
            from apps.potential.models.period_enums import PeriodKind as _PK

            card = await safe_fetch_card(
                card_fetcher,
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            if card is None:
                callback_answer.text = MainCardTemplates.popup_contact_not_found()
                return
            if card.period.kind == _PK.WAITING:
                fire_and_forget_sub_period_render(
                    callback.bot,
                    telegram_id,
                    card=card,
                    state=card.period,
                    msg_id=msg_id,
                )
            else:
                await enter_period_picker(
                    callback, state, contact_id, card_fetcher=card_fetcher
                )
            return

        if action == PeriodMenuAction.COKE:
            from apps.potential.features.potential_pipeline.handlers.track_a.coke_start_picker import (  # noqa: E501
                enter_coke_picker,
            )
            from apps.potential.features.potential_pipeline.render.sub_coke import (
                fire_and_forget_sub_coke_render,
            )

            card = await safe_fetch_card(
                card_fetcher,
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            if card is None:
                callback_answer.text = MainCardTemplates.popup_contact_not_found()
                return
            if card.coke.kind == _CK.ACTIVE:
                fire_and_forget_sub_coke_render(
                    callback.bot,
                    telegram_id,
                    card=card,
                    state=card.coke,
                    msg_id=msg_id,
                )
            else:
                await enter_coke_picker(
                    callback, state, contact_id, card_fetcher=card_fetcher
                )
            return

    return router
