"""[🏁❌ Не попала в программу] one-step TextInputWithLLMFlow (Phase S12)."""

from __future__ import annotations

from typing import Literal

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
    normalize_text_input,
)
from libs.templates.flows import flow_prompt_text_input
from potential.errors import FinalePreconditionsNotMet, FinaleWriteError
from potential.features.potential_pipeline.callbacks import (
    FinalSub,
    FinalSubAction,
)
from potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
)
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)
from potential.features.potential_pipeline.render.main_card import (
    render_main_card,
)
from potential.features.potential_pipeline.render.sub_finale import (
    fire_and_forget_sub_finale_render,
)
from potential.features.potential_pipeline.templates.finale_not_joined import (
    FinaleNotJoinedTemplates,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import (
    CardFetcher,
    ListPageFetcher,
    LLMNormalizer,
    NotJoinedMarker,
)
from potential.services.track_state.filter_migration import parse_filter_or_default

logger = structlog.get_logger(__name__)


class FinaleNotJoinedSG(StatesGroup):
    waiting_input = State()


def create_finale_not_joined_router() -> Router:
    config = TextInputLLMConfig(
        states=FinaleNotJoinedSG,
        entry_filter=FinalSub.filter(F.action == FinalSubAction.NOT_JOINED),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=FinaleNotJoinedTemplates.btn_cancel(),
        screen_builder=make_flow_screen_builder(
            context_ru="Не попала",
            context_uz="Qo'shilmadi",
        ),
    )
    parent = Router(name="finale_not_joined_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.message(FinaleNotJoinedSG.waiting_input, F.text)
    @inject
    async def on_input_save(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        service: FromDishka[NotJoinedMarker],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        await state.clear()
        # S13 sub-scope D: LLM failure → render main card with banner; no event written.
        if ctx.llm_failed:
            card_failed = await card_fetcher.fetch_card(
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
            )
            banner = format_llm_error_banner(ctx.error_category or "transient")
            await render_main_card(
                bot,
                ctx.telegram_id,
                card_failed,
                msg_id=ctx.entry_msg_id,
                webapp_url=settings.call.webapp_url or "",
                error_banner=banner,
            )
            return
        narrowed_lang: Literal["ru", "uz"] = "uz" if ctx.original_lang == "uz" else "ru"
        try:
            await service.mark_not_joined_program(
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
                short_ru=ctx.short_ru,
                short_uz=ctx.short_uz,
                original_lang=narrowed_lang,
                normalized_by_llm=ctx.normalized_by_llm,
                full_ru=ctx.full_ru,
                full_uz=ctx.full_uz,
            )
        except FinalePreconditionsNotMet:
            logger.info(
                "contact_not_joined_program_already_finalized",
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
            )
        except FinaleWriteError as e:
            logger.exception(
                "contact_not_joined_program_save_failed",
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
                error=type(e).__name__,
            )
            # /pr-review C3: a Message handler cannot show a popup, so route
            # the trainee back to the main card with an inline retry banner.
            # Without this branch the trainee was left staring at the prompt
            # with no feedback — silent infra failure.
            card_failed = await card_fetcher.fetch_card(
                contact_id=ctx.entity_id,
                telegram_id=ctx.telegram_id,
            )
            await render_main_card(
                bot,
                ctx.telegram_id,
                card_failed,
                msg_id=ctx.entry_msg_id,
                webapp_url=settings.call.webapp_url or "",
                error_banner=f"\n\n{MainCardTemplates.popup_save_failed_retry()}",
            )
            return
        # S14 Task 5.4 — contact's status flips to 'not_joined' (filtered
        # out of the active list). Mode 5 banner re-render is gone; navigate
        # the main message to the saved-page list (same recipe as Task 5.3
        # for joined_handler / handlers.md §32 BACK_TO_LIST).
        ui = await session.get_ui_state(ctx.telegram_id)
        page = ui["page"] or 1
        filter_key = ui["filter"]
        active_filter = parse_filter_or_default(filter_key)
        page_data = await list_fetcher.fetch_page(
            ctx.telegram_id,
            filter_=active_filter,
            page=page,
        )
        await session.save_ui_state(
            ctx.telegram_id,
            page=page_data.page,
            filter_key=filter_key,
            opened_contact_id=None,
        )
        fire_and_forget_list_render(
            bot,
            ctx.telegram_id,
            page_data,
            msg_id=ctx.entry_msg_id,
        )
        logger.info(
            "finale_not_joined_navigated_to_list",
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
            page=page_data.page,
        )

    @parent.callback_query(
        StateFilter(FinaleNotJoinedSG.waiting_input),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        telegram_id = cb.from_user.id
        await state.set_state(None)
        if entity_id == 0 or entry_msg_id == 0:
            logger.warning(
                "finale_not_joined_cancel_missing_fsm_data",
                telegram_id=telegram_id,
            )
            callback_answer.text = MainCardTemplates.popup_save_failed_retry()
            return
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_finale_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["FinaleNotJoinedSG", "create_finale_not_joined_router"]
