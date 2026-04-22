"""DatePickerFlow for "Перенести ждём месячные" -- sub-period [📅 Перенести]."""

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
    PeriodWaitingTemplates,
)
from potential.services.protocols import (
    CardFetcher,
    PeriodReschedule,
)

logger = structlog.get_logger(__name__)


class PeriodReschedulePickerSG(StatesGroup):
    waiting_date = State()


async def _title_text(
    telegram_id: int,
    entity_id: int,
    lang: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return PeriodWaitingTemplates.reschedule_title()


def _make_on_selected(
    *,
    reschedule: PeriodReschedule,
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
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev_id = card.track_a.waiting_event_id
        if prev_id is None:
            logger.warning(
                "reschedule_no_active_waiting",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            return
        await reschedule.reschedule_waiting(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev_id,
            new_expected_date=chosen,
        )
        # Re-render sub-period (stay on waiting state with new date).
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_period_render(
            bot,
            telegram_id,
            contact=card2.contact,
            state=card2.track_a,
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
    reschedule: PeriodReschedule,
    card_fetcher: CardFetcher,
) -> Router:
    config = DatePickerConfig(
        states=PeriodReschedulePickerSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.WAITING_RESCHEDULE),
        title_text=_title_text,
        btn_cancel_label=PeriodWaitingTemplates.btn_cancel_step(),
        on_selected=_make_on_selected(
            reschedule=reschedule,
            card_fetcher=card_fetcher,
        ),
        cancel_to=_make_cancel_to(card_fetcher=card_fetcher),
    )
    return create_date_picker_router(config)
