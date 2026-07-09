"""[📅 Продлить] compound 2-stage flow: CLI normalization → new end_date."""

from __future__ import annotations

import contextlib

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
    show_stage2_calendar,
)
from apps.potential.features.potential_pipeline.render.repost import (
    repost_main_card_fresh,
)
from apps.potential.features.potential_pipeline.render.sub_treatment import (
    fire_and_forget_sub_treatment_render,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.flows.text_input_cli import (
    handle_confirm_callback,
    start_cli_normalization,
)
from apps.potential.models.enums import TrackBStageKind
from apps.potential.providers.normalizer import TreatmentNormalizerProcessManager
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import (
    AdvisorContextSource,
    CardFetcher,
    TreatmentProlonger,
)
from libs.core.config import Settings
from libs.core.i18n import _lang_var, current_lang
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from libs.telegram.calendar import CalendarCallback
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound)


async def _prolong_prompt(_tid: int, _eid: int, _lang: str) -> str:
    return ActionPrompts.treatment_prolong_text()


class TreatmentProlongSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_end_date = State()


def create_treatment_prolong_flow_router() -> Router:  # noqa: C901, PLR0915
    config = TextInputLLMConfig(
        states=TreatmentProlongSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.TREATMENT_PROLONG),
        prompt_text=_prolong_prompt,
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="treatment"),
    )
    parent = Router(name="treatment_prolong_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(TreatmentProlongSG.waiting_input, F.text)
    @inject
    async def stage1_input(
        msg: Message,
        state: FSMContext,
        process_manager: FromDishka[TreatmentNormalizerProcessManager],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        advisor: FromDishka[AdvisorContextSource],
    ) -> None:
        # MODIFICATION receives the current treatment (design §4.3-4) — the
        # root of «предыдущее стиралось»: the model edits the full text instead
        # of replacing it with the manager's delta.
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        assert msg.from_user is not None
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=msg.from_user.id,
        )
        existing_text: str | None = None
        if card.treatment.kind == TrackBStageKind.ACTIVE and card.treatment.full_ru:
            existing_text = card.treatment.full_ru
        await start_cli_normalization(
            msg,
            state,
            bot,
            process_manager,
            event_context="treatment modification",
            existing_text=existing_text,
            advisor=advisor,
        )

    @parent.callback_query(
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
        StateFilter(TreatmentProlongSG.waiting_llm_review),
    )
    @inject
    async def stage1_confirm(
        cb: CallbackQuery,
        state: FSMContext,
        process_manager: FromDishka[TreatmentNormalizerProcessManager],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await handle_confirm_callback(cb, state, bot, process_manager)
        if ctx is None:
            return
        await state.update_data(
            addition_full_ru=ctx.full_ru,
            addition_full_uz=ctx.full_uz,
        )
        await state.set_state(TreatmentProlongSG.waiting_end_date)
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="treatment",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
            title_text=ActionPrompts.treatment_prolong_date(),
        )
        if calendar_msg:
            await state.update_data(calendar_msg_id=calendar_msg.message_id)

    @parent.callback_query(
        StateFilter(
            TreatmentProlongSG.waiting_input,
            TreatmentProlongSG.waiting_llm_review,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage1_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        logger.info(
            "normalizer_cancelled",
            tid=telegram_id,
            contact_id=entity_id,
            correction_count=int(data.get("correction_count", 0)),
        )
        await state.set_state(None)
        if cli_msg_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, cli_msg_ids)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_treatment_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(TreatmentProlongSG.waiting_end_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        prolonger: FromDishka[TreatmentProlonger],
        card_fetcher: FromDishka[CardFetcher],
        pot_session: FromDishka[RedisPotentialSession],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen is not None
        assert cb.from_user is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        calendar_msg_id = int(data.get("calendar_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        addition_ru = str(data.get("addition_ru", ""))
        addition_uz = str(data.get("addition_uz", ""))
        addition_full_ru = str(data.get("addition_full_ru", addition_ru))
        addition_full_uz = str(data.get("addition_full_uz", addition_uz))
        addition_lang = current_lang()
        addition_normalized = True

        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev = card.treatment.scheduled_event_id
        if prev is None:
            logger.warning(
                "treatment_prolong_no_active_treatment",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await prolonger.prolong_treatment(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            original_lang=addition_lang,
            normalized_by_llm=addition_normalized,
            new_end_date=chosen.date(),
            full_ru=addition_full_ru,
            full_uz=addition_full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        # S13 sub-scope B: SAVE → main card, not source sub-treatment.
        # Bug #1: re-post the card fresh (deletes old card + calendar + CLI).
        await repost_main_card_fresh(
            bot,
            pot_session,
            telegram_id=telegram_id,
            card=card2,
            old_msg_id=entry_msg_id,
            clutter_msg_ids=[i for i in [calendar_msg_id, *cli_msg_ids] if i],
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(TreatmentProlongSG.waiting_end_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        calendar_msg_id = int(data.get("calendar_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        delete_ids = [i for i in [calendar_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, delete_ids)
        fire_and_forget_sub_treatment_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["TreatmentProlongSG", "create_treatment_prolong_flow_router"]
