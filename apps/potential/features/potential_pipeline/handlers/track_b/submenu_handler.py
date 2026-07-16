"""S32: AnalysesMenuSub handlers — BACK + 4 independent stage dispatchers.

Each stage button dispatches by its own per-stage kind, ensuring stages
are truly independent when multiple are active simultaneously.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.callbacks import (
    AnalysesMenuAction,
    AnalysesMenuSub,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
    get_missing_anketa_fields,
)
from apps.potential.features.potential_pipeline.render.sub_donor_verdict import (
    fire_and_forget_sub_donor_verdict_render,
)
from apps.potential.features.potential_pipeline.render.sub_treatment import (
    fire_and_forget_sub_treatment_render,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import TrackBStageKind
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import CardFetcher
from apps.potential.services.track_state.verdict_plan import PlanStep, VerdictPlanState
from libs.core.config import Settings

logger = structlog.get_logger(__name__)

def _first_pending_treatment_step(plan: VerdictPlanState) -> PlanStep | None:
    """ф6 GRILL-9: the first not-yet-started 🤒 step of the doctor plan, if any."""
    for s in plan.remaining():
        if s.step == "treatment":
            return s
    return None


_ENTRY_KINDS: frozenset[TrackBStageKind] = frozenset(
    {
        TrackBStageKind.EMPTY,
        TrackBStageKind.CLOSED_SUCCESS,
        TrackBStageKind.CLOSED_NEGATIVE,
    }
)


def create_analyses_menu_router() -> Router:  # noqa: C901, PLR0915
    router = Router(name="potential_pipeline_analyses_menu")

    @router.callback_query(
        AnalysesMenuSub.filter(F.action == AnalysesMenuAction.BACK),
    )
    @inject
    async def analyses_menu_back(
        cb: CallbackQuery,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
        assert cb.from_user is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        ui_state = await session.get_ui_state(telegram_id)
        contact_id = ui_state.get("opened_contact_id")
        if contact_id is None:
            logger.warning("analyses_menu_back_no_contact", telegram_id=telegram_id)
            return
        await session.set_current_screen(telegram_id, "card")
        from apps.potential.services.safe_fetch import safe_fetch_card

        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            logger.info(
                "analyses_menu_back_contact_deleted",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=cb.message.message_id,
            webapp_url=settings.call.webapp_url or "",
        )
        logger.info(
            "analyses_menu_back_to_main",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    # ── 🧪 Анализы ──────────────────────────────────────────────────────
    @router.callback_query(
        AnalysesMenuSub.filter(F.action == AnalysesMenuAction.ANALYSES),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_analyses_stage(
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        card_fetcher: FromDishka[CardFetcher],
        session: FromDishka[RedisPotentialSession],
        settings: FromDishka[Settings],
        process_manager: FromDishka[NormalizerProcessManager],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        ui_state = await session.get_ui_state(telegram_id)
        contact_id = ui_state.get("opened_contact_id")
        if contact_id is None:
            logger.warning("submenu_analyses_no_contact", telegram_id=telegram_id)
            return

        from apps.potential.services.safe_fetch import safe_fetch_card

        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            return

        missing = get_missing_anketa_fields(card.contact, has_phones=bool(card.phones))
        if missing:
            callback_answer.text = MainCardTemplates.popup_validation_required(missing)
            return
        # 1c §4.4 (owner-locked) + 1d D5b: EMPTY, CLOSED_* AND ACTIVE all
        # enter the SAME buttonless brain dialog — the transitional waiting
        # sub-card (🟢 Сдала / 📅 / ❌) is GONE; reschedule/close/question are
        # conducted via the reschedule_send/close_send/deliver_to_topic tools.
        from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (  # noqa: E501
            enter_producer_dialog,
        )

        await _send_inbox_items(cb, card, section="analyses", state=state)
        await enter_producer_dialog(
            cb,
            state,
            contact_id,
            card=card,
            bot=cb.bot,
            manager=process_manager,
        )

    # ── 🥼 1-й врач ─────────────────────────────────────────────────────
    @router.callback_query(
        AnalysesMenuSub.filter(F.action == AnalysesMenuAction.DOCTOR_1ST),
    )
    @inject
    async def on_doctor_1st_stage(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        ui_state = await session.get_ui_state(telegram_id)
        contact_id = ui_state.get("opened_contact_id")
        if contact_id is None:
            logger.warning("submenu_doctor_1st_no_contact", telegram_id=telegram_id)
            return

        from apps.potential.services.safe_fetch import safe_fetch_card

        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            return
        msg_id = cb.message.message_id

        if card.doctor_1st.kind in _ENTRY_KINDS:
            from apps.potential.features.potential_pipeline.handlers.track_b.doctor_1st_entry_picker import (  # noqa: E501
                enter_doctor_1st_picker,
            )

            await enter_doctor_1st_picker(
                cb,
                state,
                contact_id,
                card_fetcher=card_fetcher,
            )
            logger.info(
                "submenu_doctor_1st_picker",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        if card.doctor_1st.kind == TrackBStageKind.ACTIVE:
            from apps.potential.features.potential_pipeline.render.sub_doctor_1st import (  # noqa: E501
                fire_and_forget_sub_doctor_1st_render,
            )

            fire_and_forget_sub_doctor_1st_render(
                cb.bot,
                telegram_id,
                card=card,
                msg_id=msg_id,
            )
            await _send_inbox_items(cb, card, section="doctor", state=state)
            logger.info(
                "submenu_doctor_1st_sub_card",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        logger.warning(
            "submenu_doctor_1st_unknown_kind",
            telegram_id=telegram_id,
            contact_id=contact_id,
            kind=card.doctor_1st.kind.value,
        )

    # ── 🤒 Лечение ──────────────────────────────────────────────────────
    @router.callback_query(
        AnalysesMenuSub.filter(F.action == AnalysesMenuAction.TREATMENT),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_treatment_stage(
        cb: CallbackQuery,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        ui_state = await session.get_ui_state(telegram_id)
        contact_id = ui_state.get("opened_contact_id")
        if contact_id is None:
            logger.warning("submenu_treatment_no_contact", telegram_id=telegram_id)
            return

        from apps.potential.services.safe_fetch import safe_fetch_card

        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            return
        msg_id = cb.message.message_id

        if card.treatment.kind == TrackBStageKind.ACTIVE:
            fire_and_forget_sub_treatment_render(
                cb.bot,
                telegram_id,
                card=card,
                msg_id=msg_id,
            )
            logger.info(
                "submenu_treatment_sub_card",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        if card.treatment.kind in _ENTRY_KINDS:
            step = _first_pending_treatment_step(card.verdict_plan)
            if step is not None:
                # ф6 GRILL-9: a conveyor cure-first girl opens her pending 🤒 step.
                from apps.potential.features.potential_pipeline.handlers.track_b.verdict_treatment_flow import (  # noqa: E501
                    enter_conveyor_treatment,
                )

                await enter_conveyor_treatment(
                    cb, state, contact_id, card=card, step=step
                )
                return
            from apps.potential.features.potential_pipeline.templates.track_b_menu import (  # noqa: E501
                TrackBMenuTemplates,
            )

            callback_answer.text = TrackBMenuTemplates.popup_treatment_not_active()
            logger.info(
                "submenu_treatment_blocked",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        logger.warning(
            "submenu_treatment_unknown_kind",
            telegram_id=telegram_id,
            contact_id=contact_id,
            kind=card.treatment.kind.value,
        )

    # ── 🥼🥼 2-й врач ───────────────────────────────────────────────────
    @router.callback_query(
        AnalysesMenuSub.filter(F.action == AnalysesMenuAction.DOCTOR_2ND),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_doctor_2nd_stage(
        cb: CallbackQuery,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        ui_state = await session.get_ui_state(telegram_id)
        contact_id = ui_state.get("opened_contact_id")
        if contact_id is None:
            logger.warning("submenu_doctor_2nd_no_contact", telegram_id=telegram_id)
            return

        from apps.potential.services.safe_fetch import safe_fetch_card

        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            return
        block = card.age_block
        if block is not None and block.donor_blocked:
            from apps.potential.features.potential_pipeline.templates.analysis_templates import (  # noqa: E501
                ProgramChoiceTemplates,
            )

            callback_answer.text = (
                ProgramChoiceTemplates.popup_donor_age_limit()
                if block.donor_blocked_by == "age"
                else ProgramChoiceTemplates.popup_donor_rejected_2nd()
            )
            logger.info(
                "doctor_2nd_donor_blocked",
                telegram_id=telegram_id,
                contact_id=contact_id,
                age=block.age,
                blocked_by=block.donor_blocked_by,
            )
            return
        msg_id = cb.message.message_id

        if card.doctor_2nd.kind == TrackBStageKind.ACTIVE:
            fire_and_forget_sub_donor_verdict_render(
                cb.bot,
                telegram_id,
                card=card,
                msg_id=msg_id,
            )
            logger.info(
                "submenu_doctor_2nd_sub_card",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        if card.doctor_2nd.kind in _ENTRY_KINDS:
            from apps.potential.features.potential_pipeline.handlers.track_b.doctor_2nd_entry_picker import (  # noqa: E501
                enter_doctor_2nd_picker,
            )

            await enter_doctor_2nd_picker(
                cb,
                state,
                contact_id,
                card_fetcher=card_fetcher,
            )
            logger.info(
                "submenu_doctor_2nd_picker",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        logger.warning(
            "submenu_doctor_2nd_unknown_kind",
            telegram_id=telegram_id,
            contact_id=contact_id,
            kind=card.doctor_2nd.kind.value,
        )

    return router

async def _send_inbox_items(
    cb: CallbackQuery,
    card: PotentialCardData,
    *,
    section: str,
    state: FSMContext | None = None,
) -> None:
    """f7 §4.9-2: one message per unread group_key cluster, each with the two
    blue item buttons (reply / mark-read); nothing when all read."""
    from apps.potential.features.potential_pipeline.handlers.track_b.inbox import (
        InboxCb,
    )
    from apps.potential.features.potential_pipeline.render.inbox_items import (
        build_inbox_items,
    )
    from apps.potential.features.potential_pipeline.templates.inbox import (
        InboxTemplates,
    )
    from libs.telegram.colored_button import styled_button

    assert cb.bot is not None
    assert cb.from_user is not None
    sec = "d" if section == "doctor" else "a"
    sent_ids: list[int] = []
    for item in build_inbox_items(card.events, section=section):
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    styled_button(
                        InboxTemplates.btn_reply(),
                        InboxCb(act="r", gk=item.group_key, sec=sec).pack(),
                        style="primary",
                    ),
                    styled_button(
                        InboxTemplates.btn_read(),
                        InboxCb(act="k", gk=item.group_key, sec=sec).pack(),
                        style="primary",
                    ),
                ]
            ]
        )
        sent = await cb.bot.send_message(
            chat_id=cb.from_user.id, text=item.text, reply_markup=kb
        )
        sent_ids.append(sent.message_id)
    if state is not None and sent_ids:
        # the reply button hides the sibling items (f7 §4.9-4)
        await state.update_data(inbox_item_msg_ids=sent_ids)
