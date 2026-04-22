"""DatePickerFlow for "Начала пить коки" -- sub-period [💊 Пьёт коки] entry.

Entry: PeriodSub.WAITING_START_COKE click from sub-period sub-card.
On select: complete_and_schedule(period_started + coke_course) -> COKE_ACTIVE.
Cancel: returns to sub-period (not main card).
"""

from __future__ import annotations

from datetime import date

import structlog
from aiogram import Bot, F, Router
from aiogram.fsm.state import State, StatesGroup

from libs.flows.date_picker import (
    CancelTo,
    DatePickerConfig,
    OnSelected,
    create_date_picker_router,
)
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.render.sub_period import (
    fire_and_forget_sub_period_render,
)
from potential.features.potential_pipeline.templates.period_templates import (
    CokeActiveTemplates,
    PeriodWaitingTemplates,
)
from potential.services.protocols import (
    CardFetcher,
    CokeStartTransition,
)

logger = structlog.get_logger(__name__)


class CokeStartPickerSG(StatesGroup):
    waiting_date = State()


async def _title_text(
    telegram_id: int,
    entity_id: int,
    lang: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return CokeActiveTemplates.picker_title()


def _make_on_selected(
    *,
    transition: CokeStartTransition,
    card_fetcher: CardFetcher,
) -> OnSelected:
    async def on_selected(
        bot: Bot,
        telegram_id: int,
        thread_id: int,
        entity_id: int,
        entry_msg_id: int,
        chosen: date,
    ) -> None:
        _ = thread_id
        # Re-fetch card to grab the active waiting_event_id for the chain.
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev_id = card.track_a.waiting_event_id
        if prev_id is None:
            logger.warning(
                "coke_start_no_active_waiting",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            return
        await transition.start_coke_from_waiting(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_waiting_event_id=prev_id,
            start_date=chosen,
        )
        # Re-fetch and render main card with new COKE_ACTIVE state.
        from potential.features.potential_pipeline.render.main_card import (
            fire_and_forget_card_render,
        )

        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card2,
            msg_id=entry_msg_id,
        )

    return on_selected


def _make_cancel_to(*, card_fetcher: CardFetcher) -> CancelTo:
    async def cancel_to(
        bot: Bot,
        telegram_id: int,
        thread_id: int,
        entity_id: int,
        msg_id: int,
    ) -> None:
        _ = thread_id
        # Cancel returns to sub-period (waiting) sub-card, not main card.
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
    transition: CokeStartTransition,
    card_fetcher: CardFetcher,
) -> Router:
    config = DatePickerConfig(
        states=CokeStartPickerSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.WAITING_START_COKE),
        title_text=_title_text,
        btn_cancel_label=PeriodWaitingTemplates.btn_cancel_step(),
        on_selected=_make_on_selected(
            transition=transition,
            card_fetcher=card_fetcher,
        ),
        cancel_to=_make_cancel_to(card_fetcher=card_fetcher),
    )
    return create_date_picker_router(config)
