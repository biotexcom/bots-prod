"""Program-choice screen — SURROGATE / SURROGATE_DONOR / OTHER / BACK.

Shown between [🧪 Анализы] tap and the analyses date picker for all contacts
with a known age. For contacts over 31, the donor button is styled 'danger'
and blocked by a popup. When program_type is already set, an OTHER button
appears allowing the trainee to skip re-selection. BACK re-renders the main card.

Source-of-truth for `contact_id`: FSM data (set on entry).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import structlog
from aiogram import Bot, F, Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from apps.potential.common.constants import DONOR_AGE_MAX_INCLUSIVE
from apps.potential.features.potential_pipeline.callbacks import (
    ProgramChoice,
    ProgramChoiceAction,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
)
from apps.potential.features.potential_pipeline.render.sub_track_b_menu import (
    fire_and_forget_sub_track_b_menu_render,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ProgramChoiceTemplates,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import ProgramType, TrackBStageKind
from apps.potential.services.protocols import CardFetcher
from apps.potential.services.track_state.effective_program import is_donor_rejected
from libs.core.config import Settings
from libs.telegram.colored_button import ButtonStyle, styled_button
from libs.telegram.edit_message import edit_message as _edit_message_default

logger = structlog.get_logger(__name__)


class ProgramChoiceSG(StatesGroup):
    picking = State()


def _build_keyboard(
    program_type: str | None = None, *, donor_blocked: bool = False
) -> InlineKeyboardMarkup:
    # B2/B3: one button per row, donor style on BOTH donor-containing buttons.
    donor_style: ButtonStyle = "danger" if donor_blocked else "primary"
    rows: list[list[InlineKeyboardButton]] = [
        [
            styled_button(
                ProgramChoiceTemplates.btn_surrogate_donor(),
                ProgramChoice(action=ProgramChoiceAction.SURROGATE_DONOR).pack(),
                style=donor_style,
            )
        ],
        [
            styled_button(
                ProgramChoiceTemplates.btn_surrogate(),
                ProgramChoice(action=ProgramChoiceAction.SURROGATE).pack(),
                style="primary",
            )
        ],
        [
            styled_button(
                ProgramChoiceTemplates.btn_donor(),
                ProgramChoice(action=ProgramChoiceAction.DONOR).pack(),
                style=donor_style,
            )
        ],
    ]
    if program_type is not None:
        rows.append(
            [
                styled_button(
                    ProgramChoiceTemplates.btn_other(),
                    ProgramChoice(action=ProgramChoiceAction.OTHER).pack(),
                    style="primary",
                )
            ]
        )
    rows.append(
        [
            styled_button(
                ProgramChoiceTemplates.btn_back(),
                ProgramChoice(action=ProgramChoiceAction.BACK).pack(),
                style="primary",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def enter_program_choice(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    *,
    card_fetcher: CardFetcher,
    program_type: str | None = None,
    edit_message: Callable[..., Awaitable[None]] = _edit_message_default,
    settings: FromDishka[Settings],
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=callback.from_user.id,
    )
    header = build_flow_screen_text(card=card)
    text = f"{header}\n\n{ProgramChoiceTemplates.screen_title()}"
    age = card.contact.age
    over_age = age is not None and age > DONOR_AGE_MAX_INCLUSIVE
    donor_rejected = is_donor_rejected(card.events)
    donor_blocked = over_age or donor_rejected
    await state.update_data(contact_id=contact_id)
    await state.set_state(ProgramChoiceSG.picking)
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=text,
        reply_markup=_build_keyboard(program_type, donor_blocked=donor_blocked),
    )
    logger.info(
        "program_choice_entered",
        telegram_id=callback.from_user.id,
        contact_id=contact_id,
        program_type=program_type,
    )


# Picker import is delayed to avoid a circular dependency.
async def _default_enter_picker(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    is_retake: bool,
    card: PotentialCardData | None = None,
    program_type: str | None = None,
) -> None:
    from apps.potential.features.potential_pipeline.handlers.track_b.analyses_picker import (  # noqa: E501
        enter_analyses_picker,
    )

    await enter_analyses_picker(
        callback,
        state,
        contact_id,
        is_retake,
        card=card,
        program_type=program_type,
    )


_ACTION_TO_PROGRAM: dict[ProgramChoiceAction, str] = {
    ProgramChoiceAction.SURROGATE: ProgramType.SURROGATE.value,
    ProgramChoiceAction.SURROGATE_DONOR: ProgramType.SURROGATE_DONOR.value,
    ProgramChoiceAction.DONOR: ProgramType.DONOR.value,
}

_DONOR_ACTIONS = (
    ProgramChoiceAction.SURROGATE_DONOR,
    ProgramChoiceAction.DONOR,
)


async def handle_program_choice_pick(
    callback: CallbackQuery,
    callback_data: ProgramChoice,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
    callback_answer: CallbackAnswer,
    enter_analyses_picker: Callable[..., Awaitable[None]] = _default_enter_picker,
) -> None:
    assert callback.from_user is not None
    telegram_id = callback.from_user.id
    data = await state.get_data()
    contact_id = data.get("contact_id")
    if contact_id is None:
        logger.warning(
            "program_choice_pick_no_contact_id",
            telegram_id=telegram_id,
        )
        return
    card = await card_fetcher.fetch_card(
        contact_id=int(contact_id),
        telegram_id=telegram_id,
    )
    if callback_data.action in _DONOR_ACTIONS:
        # B10 precedence: the rejection check runs BEFORE the age check — it is
        # the more specific, medical-final reason.
        if is_donor_rejected(card.events):
            callback_answer.text = ProgramChoiceTemplates.popup_donor_rejected()
            logger.info(
                "program_choice_donor_rejected_blocked",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        if card.contact.age is not None and card.contact.age > DONOR_AGE_MAX_INCLUSIVE:
            callback_answer.text = ProgramChoiceTemplates.popup_donor_age_limit()
            logger.info(
                "program_choice_donor_age_blocked",
                telegram_id=telegram_id,
                contact_id=contact_id,
                age=card.contact.age,
            )
            return
    program_type = _ACTION_TO_PROGRAM[callback_data.action]
    await state.update_data(pending_program_type=program_type)
    logger.info(
        "program_choice_picked",
        telegram_id=telegram_id,
        contact_id=contact_id,
        program_type=program_type,
    )
    await enter_analyses_picker(
        callback,
        state,
        int(contact_id),
        False,
        card=card,
        program_type=program_type,
    )


async def handle_program_choice_other(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
) -> None:
    assert callback.from_user is not None
    data = await state.get_data()
    contact_id = data.get("contact_id")
    if contact_id is None:
        logger.warning(
            "program_choice_other_no_contact_id", telegram_id=callback.from_user.id
        )
        return
    telegram_id = callback.from_user.id
    from apps.potential.services.safe_fetch import safe_fetch_card

    card = await safe_fetch_card(
        card_fetcher,
        contact_id=int(contact_id),
        telegram_id=telegram_id,
    )
    if card is None:
        return
    is_retake = card.analyses.kind in (
        TrackBStageKind.CLOSED_SUCCESS,
        TrackBStageKind.CLOSED_NEGATIVE,
    )
    logger.info(
        "program_choice_other",
        telegram_id=telegram_id,
        contact_id=contact_id,
        is_retake=is_retake,
    )
    await _default_enter_picker(
        callback,
        state,
        int(contact_id),
        is_retake,
        card=card,
    )


async def handle_program_choice_back(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
    bot: Bot,
) -> None:
    assert callback.from_user is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id
    data = await state.get_data()
    contact_id = data.get("contact_id")
    await state.clear()
    if contact_id is None:
        logger.warning(
            "program_choice_back_no_contact_id",
            telegram_id=telegram_id,
        )
        return
    card = await card_fetcher.fetch_card(
        contact_id=int(contact_id),
        telegram_id=telegram_id,
    )
    fire_and_forget_sub_track_b_menu_render(
        bot,
        telegram_id,
        card=card,
        msg_id=callback.message.message_id,
    )
    logger.info(
        "program_choice_back",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )


def create_program_choice_router() -> Router:
    parent = Router(name="program_choice")

    @parent.callback_query(
        ProgramChoice.filter(
            F.action.in_(
                {
                    ProgramChoiceAction.SURROGATE,
                    ProgramChoiceAction.SURROGATE_DONOR,
                    ProgramChoiceAction.DONOR,
                }
            ),
        ),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_pick(
        callback: CallbackQuery,
        callback_data: ProgramChoice,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        await handle_program_choice_pick(
            callback,
            callback_data,
            state,
            card_fetcher=card_fetcher,
            callback_answer=callback_answer,
        )

    @parent.callback_query(
        ProgramChoice.filter(F.action == ProgramChoiceAction.OTHER),
    )
    @inject
    async def on_other(
        callback: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        await handle_program_choice_other(
            callback,
            state,
            card_fetcher=card_fetcher,
        )

    @parent.callback_query(
        ProgramChoice.filter(F.action == ProgramChoiceAction.BACK),
    )
    @inject
    async def on_back(
        callback: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        await handle_program_choice_back(
            callback,
            state,
            card_fetcher=card_fetcher,
            bot=bot,
        )

    return parent


__all__ = [
    "ProgramChoiceSG",
    "create_program_choice_router",
    "enter_program_choice",
    "handle_program_choice_back",
    "handle_program_choice_other",
    "handle_program_choice_pick",
]
