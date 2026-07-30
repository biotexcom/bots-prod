"""S32: AnalysesMenuSub handlers — BACK + 4 independent stage dispatchers.

Each stage button dispatches by its own per-stage kind, ensuring stages
are truly independent when multiple are active simultaneously.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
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
from apps.potential.features.potential_pipeline.render.sub_treatment import (
    fire_and_forget_sub_treatment_render,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.models.enums import TrackBStageKind
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.redis_potential_session import (
    SCREEN_CARD,
    RedisPotentialSession,
)
from apps.potential.services.protocols import CardFetcher
from apps.potential.services.track_state.verdict_plan import PlanStep, VerdictPlanState
from libs.core.config import Settings

if TYPE_CHECKING:
    from apps.potential.models.card_data import PotentialCardData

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


async def _open_card_or_none(
    cb: CallbackQuery,
    *,
    telegram_id: int,
    card_fetcher: CardFetcher,
    session: RedisPotentialSession,
    no_contact_event: str,
) -> tuple[int, PotentialCardData] | None:
    """The four stage dispatchers' shared preamble: her contact_id from the
    open session, then her card via safe-fetch. `None` means the caller
    already has nothing to do — the no-contact case logs `no_contact_event`
    itself; a vanished-contact card logs nothing (`safe_fetch_card`'s own
    silent path)."""
    ui_state = await session.get_ui_state(telegram_id)
    contact_id = ui_state.get("opened_contact_id")
    if contact_id is None:
        logger.warning(no_contact_event, telegram_id=telegram_id)
        return None
    from apps.potential.services.safe_fetch import safe_fetch_card

    card = await safe_fetch_card(
        card_fetcher, contact_id=contact_id, telegram_id=telegram_id
    )
    if card is None:
        return None
    return contact_id, card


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
        await session.set_current_screen(telegram_id, SCREEN_CARD)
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
        resolved = await _open_card_or_none(
            cb,
            telegram_id=telegram_id,
            card_fetcher=card_fetcher,
            session=session,
            no_contact_event="submenu_analyses_no_contact",
        )
        if resolved is None:
            return
        contact_id, card = resolved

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

        await enter_producer_dialog(
            cb,
            state,
            contact_id,
            card=card,
            bot=cb.bot,
            manager=process_manager,
            session=session,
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
        process_manager: FromDishka[NormalizerProcessManager],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        resolved = await _open_card_or_none(
            cb,
            telegram_id=telegram_id,
            card_fetcher=card_fetcher,
            session=session,
            no_contact_event="submenu_doctor_1st_no_contact",
        )
        if resolved is None:
            return
        contact_id, card = resolved
        # fix-2 change 15 (owner: «нигде из этих не будет кнопок кроме назад»):
        # EMPTY, CLOSED_* and ACTIVE all enter the SAME buttonless brain dialog
        # the 🧪 stage already enters (the 1c §4.4 precedent). What the manager
        # does here is CORRESPONDENCE with the doctor, and every tool it needs
        # already exists — the conveyor writes the verdict itself.
        from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (  # noqa: E501
            enter_producer_dialog,
        )

        await enter_producer_dialog(
            cb,
            state,
            contact_id,
            card=card,
            bot=cb.bot,
            manager=process_manager,
            session=session,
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
        resolved = await _open_card_or_none(
            cb,
            telegram_id=telegram_id,
            card_fetcher=card_fetcher,
            session=session,
            no_contact_event="submenu_treatment_no_contact",
        )
        if resolved is None:
            return
        contact_id, card = resolved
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
        state: FSMContext,
        callback_answer: CallbackAnswer,
        card_fetcher: FromDishka[CardFetcher],
        session: FromDishka[RedisPotentialSession],
        process_manager: FromDishka[NormalizerProcessManager],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        resolved = await _open_card_or_none(
            cb,
            telegram_id=telegram_id,
            card_fetcher=card_fetcher,
            session=session,
            no_contact_event="submenu_doctor_2nd_no_contact",
        )
        if resolved is None:
            return
        contact_id, card = resolved
        # fix-2 change 15 (owner: «нигде из этих не будет кнопок кроме назад»):
        # EMPTY, CLOSED_* and ACTIVE all enter the SAME buttonless brain dialog
        # the 🧪 stage already enters (the 1c §4.4 precedent). What the manager
        # does here is CORRESPONDENCE with the doctor, and every tool it needs
        # already exists — the conveyor writes the verdict itself.
        block = card.age_block
        if block is not None and block.donor_blocked:
            # fix-3 §4.3: the button is already painted danger for this girl —
            # opening a doctor dialog on a closed donor programme only wastes
            # the doctor's time. A self-dismissing toast, never a modal
            # (middleware.md §5), and no entry.
            from apps.potential.features.potential_pipeline.templates.track_b_menu import (  # noqa: E501
                TrackBMenuTemplates,
            )

            callback_answer.text = (
                TrackBMenuTemplates.popup_donor_blocked_doctor()
                if block.donor_blocked_by == "doctor"
                else TrackBMenuTemplates.popup_donor_blocked_age()
            )
            logger.info(
                "submenu_doctor_2nd_blocked",
                telegram_id=telegram_id,
                contact_id=contact_id,
                blocked_by=block.donor_blocked_by,
            )
            return
        from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (  # noqa: E501
            enter_producer_dialog,
        )

        await enter_producer_dialog(
            cb,
            state,
            contact_id,
            card=card,
            bot=cb.bot,
            manager=process_manager,
            session=session,
        )

    return router
