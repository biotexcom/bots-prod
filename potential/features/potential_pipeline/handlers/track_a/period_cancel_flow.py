"""TextInputWithLLMFlow for [❌ Отменить] from sub-period (period_cancelled)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import structlog
from aiogram import Bot, F, Router
from aiogram.fsm.state import State, StatesGroup

from libs.flows.date_picker import CancelTo
from libs.flows.text_input_llm import (
    SaveContext,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_period import (
    fire_and_forget_sub_period_render,
)
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodCancelTemplates,
)
from potential.services.protocols import (
    CardFetcher,
    LLMNormalizer,
    PeriodCanceller,
)

logger = structlog.get_logger(__name__)


class PeriodCancelSG(StatesGroup):
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


# --- Text getters (required signatures for TextInputLLMConfig) ---


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return PeriodCancelTemplates.prompt()


async def _confirm(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return PeriodCancelTemplates.confirm(
        original=original,
        normalized=normalized,
    )


async def _manual(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return PeriodCancelTemplates.manual_prompt()


async def _llm_failed(
    telegram_id: int,
    entity_id: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang, normalized
    return PeriodCancelTemplates.llm_failed(original=original)


def _make_on_save_with_bot(
    *,
    bot: Bot,
    canceller: PeriodCanceller,
    card_fetcher: CardFetcher,
) -> Callable[[SaveContext], Awaitable[None]]:
    async def on_save(ctx: SaveContext) -> None:
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.track_a.waiting_event_id
        if prev is None:
            logger.warning(
                "period_cancel_no_active_waiting",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            return
        await canceller.cancel_waiting_period(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            previous_event_id=prev,
            reason_ru=ctx.reason_ru,
            reason_uz=ctx.reason_uz,
            original_lang=ctx.original_lang,
            normalized_by_llm=ctx.normalized_by_llm,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            ctx.telegram_id,
            card2,
            msg_id=ctx.entry_msg_id,
        )

    return on_save


def _make_cancel_to(*, card_fetcher: CardFetcher) -> CancelTo:
    async def cancel_to(
        bot: Bot,
        telegram_id: int,
        thread_id: int,
        entity_id: int,
        msg_id: int,
    ) -> None:
        _ = thread_id
        # Return to sub-period (waiting) sub-card.
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_period_render(
            bot,
            telegram_id,
            contact=card.contact,
            state=card.track_a,
            msg_id=msg_id,
        )

    return cancel_to


def build_router(
    *,
    bot: Bot,
    canceller: PeriodCanceller,
    card_fetcher: CardFetcher,
    llm: LLMNormalizer,
) -> Router:
    config = TextInputLLMConfig(
        states=PeriodCancelSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.WAITING_CANCEL),
        prompt_text=_prompt,
        confirm_text=_confirm,
        manual_prompt_text=_manual,
        llm_failed_text=_llm_failed,
        on_save=_make_on_save_with_bot(
            bot=bot,
            canceller=canceller,
            card_fetcher=card_fetcher,
        ),
        cancel_to=_make_cancel_to(card_fetcher=card_fetcher),
        btn_save_label=PeriodCancelTemplates.btn_save(),
        btn_edit_label=PeriodCancelTemplates.btn_edit(),
        btn_cancel_label=PeriodCancelTemplates.btn_cancel(),
    )
    return create_text_input_llm_router(config, llm=llm)
