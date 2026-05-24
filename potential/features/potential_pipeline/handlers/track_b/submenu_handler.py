"""S32: AnalysesMenuSub handlers — BACK + 4 independent stage dispatchers.

Each stage button dispatches by its own per-stage kind, ensuring stages
are truly independent when multiple are active simultaneously.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from potential.common.constants import DONOR_AGE_MAX_INCLUSIVE
from potential.features.potential_pipeline.callbacks import (
    AnalysesMenuAction,
    AnalysesMenuSub,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
    get_missing_anketa_fields,
)
from potential.features.potential_pipeline.render.sub_analyses_result import (
    fire_and_forget_sub_analyses_result_render,
)
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    fire_and_forget_sub_analyses_waiting_render,
)
from potential.features.potential_pipeline.render.sub_donor_verdict import (
    fire_and_forget_sub_donor_verdict_render,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    fire_and_forget_sub_treatment_render,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.enums import ProgramType, TrackBStageKind
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher, ProgramTypeSetter

logger = structlog.get_logger(__name__)

_ENTRY_KINDS: frozenset[TrackBStageKind] = frozenset(
    {
        TrackBStageKind.EMPTY,
        TrackBStageKind.CLOSED_SUCCESS,
        TrackBStageKind.CLOSED_NEGATIVE,
    }
)


def create_analyses_menu_router() -> Router:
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
        from potential.services.safe_fetch import safe_fetch_card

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
        program_type_setter: FromDishka[ProgramTypeSetter],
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

        from potential.services.safe_fetch import safe_fetch_card

        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            return
        track_b = card.track_b
        msg_id = cb.message.message_id

        if card.analyses.kind in _ENTRY_KINDS:
            contact = card.contact
            missing = get_missing_anketa_fields(contact, has_phones=bool(card.phones))
            if missing:
                callback_answer.text = MainCardTemplates.popup_validation_required(
                    missing
                )
                return
            if contact.age is not None:
                from potential.features.potential_pipeline.handlers.track_b.program_choice import (  # noqa: E501
                    enter_program_choice,
                )

                await enter_program_choice(
                    cb,
                    state,
                    contact_id,
                    card_fetcher=card_fetcher,
                    program_type=contact.program_type,
                    contact_age=contact.age,
                    settings=settings,
                )
                return
            if contact.program_type is None:
                await program_type_setter.set_program_type(
                    contact_id=contact_id,
                    telegram_id=telegram_id,
                    program_type=ProgramType.SURROGATE.value,
                )
            from potential.features.potential_pipeline.handlers.track_b.analyses_picker import (  # noqa: E501
                enter_analyses_picker,
            )

            await enter_analyses_picker(cb, state, contact_id, False, card=card)
            logger.info(
                "submenu_analyses_picker",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        if card.analyses.kind == TrackBStageKind.ACTIVE:
            if track_b.submitted_at is not None:
                fire_and_forget_sub_analyses_result_render(
                    cb.bot,
                    telegram_id,
                    card=card,
                    state=track_b,
                    msg_id=msg_id,
                )
            else:
                fire_and_forget_sub_analyses_waiting_render(
                    cb.bot,
                    telegram_id,
                    card=card,
                    state=track_b,
                    msg_id=msg_id,
                )
            logger.info(
                "submenu_analyses_sub_card",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        logger.warning(
            "submenu_analyses_unknown_kind",
            telegram_id=telegram_id,
            contact_id=contact_id,
            kind=card.analyses.kind.value,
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

        from potential.services.safe_fetch import safe_fetch_card

        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            return
        msg_id = cb.message.message_id

        if card.doctor_1st.kind in _ENTRY_KINDS:
            from potential.features.potential_pipeline.handlers.track_b.doctor_1st_entry_picker import (  # noqa: E501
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
            from potential.features.potential_pipeline.render.sub_doctor_1st import (
                fire_and_forget_sub_doctor_1st_render,
            )

            fire_and_forget_sub_doctor_1st_render(
                cb.bot,
                telegram_id,
                card=card,
                msg_id=msg_id,
            )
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

        from potential.services.safe_fetch import safe_fetch_card

        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            return
        track_b = card.track_b
        msg_id = cb.message.message_id

        if card.treatment.kind == TrackBStageKind.ACTIVE:
            fire_and_forget_sub_treatment_render(
                cb.bot,
                telegram_id,
                card=card,
                state=track_b,
                msg_id=msg_id,
            )
            logger.info(
                "submenu_treatment_sub_card",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        if card.treatment.kind in _ENTRY_KINDS:
            from potential.features.potential_pipeline.templates.track_b_menu import (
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

        from potential.services.safe_fetch import safe_fetch_card

        card = await safe_fetch_card(
            card_fetcher,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            return
        if card.contact.age is not None and card.contact.age > DONOR_AGE_MAX_INCLUSIVE:
            from potential.features.potential_pipeline.templates.analysis_templates import (  # noqa: E501
                ProgramChoiceTemplates,
            )

            callback_answer.text = ProgramChoiceTemplates.popup_donor_age_limit()
            logger.info(
                "doctor_2nd_donor_age_blocked",
                telegram_id=telegram_id,
                contact_id=contact_id,
                age=card.contact.age,
            )
            return
        track_b = card.track_b
        msg_id = cb.message.message_id

        if card.doctor_2nd.kind == TrackBStageKind.ACTIVE:
            fire_and_forget_sub_donor_verdict_render(
                cb.bot,
                telegram_id,
                card=card,
                state=track_b,
                msg_id=msg_id,
            )
            logger.info(
                "submenu_doctor_2nd_sub_card",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return

        if card.doctor_2nd.kind in _ENTRY_KINDS:
            from potential.features.potential_pipeline.handlers.track_b.doctor_2nd_entry_picker import (  # noqa: E501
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
