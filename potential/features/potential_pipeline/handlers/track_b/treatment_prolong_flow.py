"""[📅 Продлить] compound 2-stage flow: addition text → new end_date.

Phase S12 — one-step semantics for stage 1.
"""

from __future__ import annotations

import contextlib
from typing import Literal

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_cli import handle_llm_review, start_cli_normalization
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from libs.i18n import _lang_var, _t
from libs.telegram.calendar import CalendarCallback
from libs.templates.flows import FlowPrompts
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
    show_stage2_calendar,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    fire_and_forget_sub_treatment_render,
)
from potential.providers.normalizer import NormalizerProcessManager
from potential.services.protocols import (
    CardFetcher,
    TreatmentProlonger,
)

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound)


async def _prolong_prompt(_tid: int, _eid: int, _lang: str) -> str:
    return _t(
        ru="<b>«⛔ Лечение будет перезаписано»</b>",
        uz="<b>«⛔ Davolash qayta yoziladi»</b>",
    )


class TreatmentProlongSG(StatesGroup):
    waiting_input = State()
    waiting_llm_review = State()
    waiting_end_date = State()


def create_treatment_prolong_flow_router() -> Router:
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
        process_manager: FromDishka[NormalizerProcessManager],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        await start_cli_normalization(
            msg, state, bot, process_manager,
            event_context="изменение лечения",
        )


    @parent.message(TreatmentProlongSG.waiting_llm_review, F.text)
    @inject
    async def stage1_confirm(
        msg: Message,
        state: FSMContext,
        process_manager: FromDishka[NormalizerProcessManager],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await handle_llm_review(msg, state, bot, process_manager)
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
            state=card.track_b,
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
        addition_lang: Literal["ru", "uz"] = (
            "uz" if _lang_var.get() == "uz" else "ru"
        )
        addition_normalized = True

        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev = card.track_b.treatment_event_id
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
            original_lang=addition_lang,  # type: ignore[arg-type]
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
        # See PM-S13-4: tiny race window with concurrent CALL_END webhook is
        # acceptable since trainee in `potential` tab is not in `obzvon` tab.
        delete_ids = [i for i in [entry_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, delete_ids)
        render_msg_id = calendar_msg_id or entry_msg_id
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card2,
            msg_id=render_msg_id,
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
        delete_ids = [i for i in [entry_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, delete_ids)
        render_msg_id = calendar_msg_id or entry_msg_id
        fire_and_forget_sub_treatment_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=render_msg_id,
        )

    return parent


__all__ = ["TreatmentProlongSG", "create_treatment_prolong_flow_router"]
