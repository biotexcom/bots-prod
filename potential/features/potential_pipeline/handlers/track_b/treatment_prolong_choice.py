"""Phase S13 sub-scope C — [📅 Продлить] 2-button choice screen.

Closes T10 from S12. The trainee taps `[📅 Продлить]` on sub-treatment and
sees an intermediate screen with two paths:

- `[📅 Только дата]` — date-only path. Reuses the most recent treatment-chain
  event's `short_*`/`full_*` (no LLM call, no new text). Goes straight to a
  calendar picker; SAVE writes `action_extended` with reused fields.
- `[📝 Уточнить]` — clarify path. Routes to the existing `TreatmentProlongSG`
  compound flow (text input → calendar → action_extended with NEW text).
- `[◀ Назад]` — return to sub-treatment.

PM-S13-5: date-only reads the LATEST treatment event's payload, not the
initial one — multi-extension chains preserve the most recent context.

PM-S13-8: `clarify` sets `TreatmentProlongSG.waiting_input` directly (NOT
`state.clear()`), preserving `contact_id` so the existing flow can read it.
"""

from __future__ import annotations

from typing import Literal

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.filters import StateFilter
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from aiogram.utils.callback_answer import CallbackAnswer
from aiogram_calendar import SimpleCalendarCallback
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.handlers.track_b.treatment_prolong_flow import (  # noqa: E501
    TreatmentProlongSG,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    fire_and_forget_sub_treatment_render,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    TreatmentProlongChoiceTemplates,
    TreatmentProlongTemplates,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.repositories.protocols import EventReader
from potential.services.protocols import (
    CardFetcher,
    TreatmentProlonger,
)

logger = structlog.get_logger(__name__)


class TreatmentProlongChoice(CallbackData, prefix="tpc"):
    """Phase S13 sub-scope C — choice button on the intermediate screen.

    `choice` is one of "date_only" / "clarify" / "back". `contact_id`
    travels with every callback so the dispatch layer can route without
    re-reading FSM (PM-S10).
    """

    choice: Literal["date_only", "clarify", "back"]
    contact_id: int


class TreatmentProlongChoiceSG(StatesGroup):
    """FSM states for the choice screen + the date-only path's calendar."""

    waiting_choice = State()
    waiting_end_date = State()


def _choice_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    t = TreatmentProlongChoiceTemplates
    cid = contact_id
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t.btn_date_only(),
                    callback_data=TreatmentProlongChoice(
                        choice="date_only",
                        contact_id=cid,
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text=t.btn_clarify(),
                    callback_data=TreatmentProlongChoice(
                        choice="clarify",
                        contact_id=cid,
                    ).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text=t.btn_back(),
                    callback_data=TreatmentProlongChoice(
                        choice="back",
                        contact_id=cid,
                    ).pack(),
                ),
            ],
        ],
    )


def create_treatment_prolong_choice_router() -> Router:
    """Router that intercepts `TrackBSub.TREATMENT_PROLONG` BEFORE the
    legacy compound flow router so the trainee sees the choice screen first.
    """
    parent = Router(name="treatment_prolong_choice")

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.TREATMENT_PROLONG),
    )
    @inject
    async def enter_choice_screen(
        cb: CallbackQuery,
        callback_data: TrackBSub,
        state: FSMContext,
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        contact_id = int(callback_data.contact_id or 0)
        thread_id = getattr(cb.message, "message_thread_id", None) or 0
        await state.update_data(
            contact_id=contact_id,
            entry_thread_id=thread_id,
            entry_msg_id=cb.message.message_id,
        )
        await state.set_state(TreatmentProlongChoiceSG.waiting_choice)
        await edit_message(
            bot,
            chat_id=telegram_id,
            message_id=cb.message.message_id,
            text=TreatmentProlongChoiceTemplates.screen_title(),
            reply_markup=_choice_keyboard(contact_id=contact_id),
        )
        logger.info(
            "treatment_prolong_choice_entered",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    @parent.callback_query(
        StateFilter(TreatmentProlongChoiceSG.waiting_choice),
        TreatmentProlongChoice.filter(F.choice == "back"),
    )
    @inject
    async def handle_back(
        cb: CallbackQuery,
        callback_data: TreatmentProlongChoice,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        telegram_id = cb.from_user.id
        contact_id = int(callback_data.contact_id)
        data = await state.get_data()
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_treatment_render(
            bot,
            telegram_id,
            contact=card.contact,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(TreatmentProlongChoiceSG.waiting_choice),
        TreatmentProlongChoice.filter(F.choice == "clarify"),
    )
    @inject
    async def handle_clarify(
        cb: CallbackQuery,
        callback_data: TreatmentProlongChoice,
        state: FSMContext,
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        # PM-S13-8: set state directly (no clear) — preserves contact_id +
        # entry_msg_id so the existing TreatmentProlong stage1_input handler
        # has the FSM scratchpad it expects.
        await state.set_state(TreatmentProlongSG.waiting_input)
        prompt = FlowPrompts.text_input()
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=TreatmentProlongTemplates.btn_cancel(),
                        callback_data=FlowStepCb(
                            step=FlowStepAction.CANCEL,
                        ).pack(),
                    ),
                ],
            ],
        )
        await edit_message(
            bot,
            chat_id=telegram_id,
            message_id=cb.message.message_id,
            text=prompt,
            reply_markup=kb,
        )

    @parent.callback_query(
        StateFilter(TreatmentProlongChoiceSG.waiting_choice),
        TreatmentProlongChoice.filter(F.choice == "date_only"),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def handle_date_only(
        cb: CallbackQuery,
        callback_data: TreatmentProlongChoice,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        card_fetcher: FromDishka[CardFetcher],
        event_reader: FromDishka[EventReader],
        bot: FromDishka[Bot],
    ) -> None:
        """PM-S13-5: read the LATEST treatment-chain event's short/full and
        persist them as `addition_*` so the calendar SAVE reuses them.
        """
        assert cb.from_user is not None
        assert cb.message is not None
        telegram_id = cb.from_user.id
        contact_id = int(callback_data.contact_id)
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        latest_event_id = card.track_b.treatment_event_id
        if latest_event_id is None:
            logger.warning(
                "treatment_prolong_date_only_no_active_treatment",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            await state.set_state(None)
            return
        # The card's track_b.full_ru/full_uz already aggregate the chain via
        # compute_track_b's "\n+ " concat. For date-only reuse we want the
        # LATEST event's payload directly. Fetch the chain and pick by id.
        events = await event_reader.get_for_contact(contact_id)
        latest_payload: dict[str, object] = {}
        for ev in reversed(events):
            if ev.id == latest_event_id:
                latest_payload = dict(ev.payload)
                break
        # /pr-review C2: if the for-loop didn't find the event (drift between
        # card fetch and event store -- race / ON DELETE CASCADE / cleanup),
        # `latest_payload` is still empty. SAVE would then write empty
        # short_*/full_* and the trainee would get a broken track-line on the
        # main card with no recourse. Fail loudly: log + popup + bail.
        if not latest_payload:
            logger.error(
                "treatment_prolong_date_only_payload_missing",
                telegram_id=telegram_id,
                contact_id=contact_id,
                latest_event_id=latest_event_id,
            )
            await state.set_state(None)
            callback_answer.text = MainCardTemplates.popup_save_failed_retry()
            return
        addition_ru = str(latest_payload.get("short_ru", ""))
        addition_uz = str(latest_payload.get("short_uz", ""))
        addition_full_ru = str(latest_payload.get("full_ru", ""))
        addition_full_uz = str(latest_payload.get("full_uz", ""))
        await state.update_data(
            addition_ru=addition_ru,
            addition_uz=addition_uz,
            addition_full_ru=addition_full_ru,
            addition_full_uz=addition_full_uz,
            addition_lang=str(latest_payload.get("original_lang", "ru")),
            addition_normalized=bool(latest_payload.get("normalized_by_llm", False)),
        )
        await state.set_state(TreatmentProlongChoiceSG.waiting_end_date)
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        kb = await calendar.start_calendar()
        kb.inline_keyboard.append(
            [
                InlineKeyboardButton(
                    text=TreatmentProlongTemplates.btn_cancel_picker(),
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        )
        await edit_message(
            bot,
            chat_id=telegram_id,
            message_id=cb.message.message_id,
            text=TreatmentProlongTemplates.picker_title_new_end(addition_ru),
            reply_markup=kb,
        )

    @parent.callback_query(
        StateFilter(TreatmentProlongChoiceSG.waiting_end_date),
        SimpleCalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step_date_only(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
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
        assert cb.from_user is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        addition_ru = str(data.get("addition_ru", ""))
        addition_uz = str(data.get("addition_uz", ""))
        addition_full_ru = str(data.get("addition_full_ru", addition_ru))
        addition_full_uz = str(data.get("addition_full_uz", addition_uz))
        addition_lang = str(data.get("addition_lang", "ru"))
        addition_normalized = bool(data.get("addition_normalized", False))

        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev = card.track_b.treatment_event_id
        if prev is None:
            logger.warning(
                "treatment_prolong_date_only_no_active_treatment",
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
            short_ru=addition_ru,
            short_uz=addition_uz,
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
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card2,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(TreatmentProlongChoiceSG.waiting_end_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel_date_only(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_treatment_render(
            bot,
            telegram_id,
            contact=card.contact,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = [
    "TreatmentProlongChoice",
    "TreatmentProlongChoiceSG",
    "create_treatment_prolong_choice_router",
]
