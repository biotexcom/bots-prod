"""Archive flow — S17a 6-button preconfirm + Yes/No confirmation card.

Wires the `[🗑 В архив]` flow:

  Step 0  -- preconfirm: fixed 6-button 3×2 grid colored by contact data.
             `[📋 Готовая]`, `[✏️ Своя]`, `[👴 Возраст]`, `[✂️ Кесарево]`,
             `[👶 Без детей]`, `[◀ Назад]`.
  Step 1  -- confirmation card: `[✅ Да]` → archive, `[❌ Нет]` → back to
             preconfirm.
  Custom  -- `[✏️ Своя]` → CLI text normalization → confirmation card.

Routing: dispatched from `card.py::handle_pot_card_action` via the
`enter_archive_flow` function.

`reason_code` mapping:
  * `auto_criteria` — picked one of the data-driven suggestions
    (criteria_matched=[the_code]).
  * `negative_event` — picked the [📋 Готовая] button with history reason.
  * `manager_custom` — went through the manual text-input flow.

NO PII in logs: only event_id / contact_id / telegram_id / reason_code.
"""

from __future__ import annotations

import contextlib
import html as _html
from enum import StrEnum
from typing import Any

import asyncpg
import structlog
from aiogram import Bot, F, Router, flags
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramNotFound,
)
from aiogram.filters import Filter, StateFilter
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import FromDishka
from dishka.integrations.aiogram import inject
from redis.exceptions import RedisError

from apps.call_bot.services.main_message_service import MainMessageService
from apps.potential.errors import ArchiveWriteError
from apps.potential.features.potential_pipeline.handlers.archive.auto_criteria import (
    is_age_out_of_range,
    is_cesarean_too_many,
    is_no_children,
)
from apps.potential.features.potential_pipeline.handlers.navigate_to_list import (
    fetch_list_preserving_ui,
)
from apps.potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
)
from apps.potential.features.potential_pipeline.render.list_view import (
    build_list_keyboard,
    build_list_text,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from apps.potential.features.potential_pipeline.render.neg_event_line import (
    render_neg_event_line,
)
from apps.potential.features.potential_pipeline.render.repost import (
    repost_list_fresh,
)
from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from apps.potential.features.potential_pipeline.templates.archive_flow import (
    ArchiveFlowTemplates,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.flows.text_input_cli import (
    delete_cli_messages,
    handle_confirm_callback,
    start_cli_normalization,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.history_suggestion import (
    build_negative_event_suggestion,
    find_last_negative_event,
)
from apps.potential.services.protocols import (
    AdvisorContextSource,
    CardFetcher,
    ContactArchiver,
    ListPageFetcher,
)
from libs.core.config import Settings
from libs.core.errors import ContactNotFoundError
from libs.core.i18n import _lang_var
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts, static_prompt

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound)


class ArchiveFlowSG(StatesGroup):
    step0_suggestions = State()
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    confirming = State()


class ArchiveReason(StrEnum):
    READY = "ready"
    CUSTOM = "custom"
    AGE = "age"
    CESAREAN = "cesar"
    NO_CHILDREN = "no_ch"
    BACK = "back"


class ArchiveReasonCb(CallbackData, prefix="ar"):
    reason: ArchiveReason


class ArchiveConfirmAction(StrEnum):
    YES = "y"
    NO = "n"


class ArchiveConfirmCb(CallbackData, prefix="arc"):
    action: ArchiveConfirmAction


class _NeverEntry(Filter):
    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


# ---- 6-button preconfirm keyboard builder (S17a §2) ----------------------


_REASON_CONDITIONS: dict[ArchiveReason, str] = {
    ArchiveReason.READY: "has_negative_event",
    ArchiveReason.AGE: "age_out_of_range",
    ArchiveReason.CESAREAN: "cesarean_too_many",
    ArchiveReason.NO_CHILDREN: "no_children",
}


def build_preconfirm_keyboard(
    *,
    has_negative_event: bool,
    age_out_of_range: bool,
    cesarean_too_many: bool,
    no_children: bool,
) -> InlineKeyboardMarkup:
    conditions = {
        "has_negative_event": has_negative_event,
        "age_out_of_range": age_out_of_range,
        "cesarean_too_many": cesarean_too_many,
        "no_children": no_children,
    }

    def _btn(reason: ArchiveReason, label: str) -> InlineKeyboardButton:
        cond_key = _REASON_CONDITIONS.get(reason)
        is_active = cond_key is None or conditions.get(cond_key, False)
        cb_data = ArchiveReasonCb(reason=reason).pack()
        if is_active:
            return styled_button(label, cb_data, style="primary")
        return styled_button(label, cb_data, style="danger")

    t = ArchiveFlowTemplates
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(ArchiveReason.READY, t.label_ready_reason()),
                _btn(ArchiveReason.CUSTOM, t.label_custom_reason()),
            ],
            [
                _btn(ArchiveReason.AGE, t.label_age()),
                _btn(ArchiveReason.CESAREAN, t.label_cesarean()),
            ],
            [
                styled_button(
                    t.btn_cancel(),
                    ArchiveReasonCb(reason=ArchiveReason.BACK).pack(),
                    style="primary",
                ),
                _btn(ArchiveReason.NO_CHILDREN, t.label_no_children()),
            ],
        ],
    )


# ---- enter_archive_flow: dispatched from card.py --------------------------


def _build_header(card: PotentialCardData) -> str:
    from apps.potential.features.potential_pipeline.render.header import (
        build_subcard_header,
    )
    from apps.potential.features.potential_pipeline.render.program_line import (
        compute_effective_program,
    )

    program_type = compute_effective_program(card.contact, card.events)
    return build_subcard_header(
        card,
        program_type=program_type,
    )


async def enter_archive_flow(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card: PotentialCardData,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None

    contact = card.contact
    neg_suggestion = build_negative_event_suggestion(card.events)
    has_neg = neg_suggestion is not None

    age_flag = is_age_out_of_range(contact)
    cesarean_flag = is_cesarean_too_many(contact)
    no_children_flag = is_no_children(contact)

    await state.update_data(
        contact_id=contact.id,
        entry_thread_id=getattr(callback.message, "message_thread_id", None) or 0,
        entry_msg_id=callback.message.message_id,
        source_lang=_lang_var.get(),
        neg_reason_ru=neg_suggestion.reason_ru if neg_suggestion else "",
        neg_reason_uz=neg_suggestion.reason_uz if neg_suggestion else "",
        has_negative_event=has_neg,
        age_out_of_range=age_flag,
        cesarean_too_many=cesarean_flag,
        no_children_flag=no_children_flag,
    )
    await state.set_state(ArchiveFlowSG.step0_suggestions)

    header = _build_header(card)
    prompt = ArchiveFlowTemplates.preconfirm_prompt()

    neg_event = find_last_negative_event(card.events)
    neg_line = (
        render_neg_event_line(neg_event, lang=_lang_var.get(), coke=card.coke)
        if neg_event
        else ""
    )
    parts = [header]
    if neg_line:
        parts.append(neg_line)
    parts.append(prompt)
    text = "\n\n".join(parts)

    kb = build_preconfirm_keyboard(
        has_negative_event=has_neg,
        age_out_of_range=age_flag,
        cesarean_too_many=cesarean_flag,
        no_children=no_children_flag,
    )
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )
    logger.info(
        "archive_flow_entered",
        telegram_id=callback.from_user.id,
        contact_id=contact.id,
    )


# ---- popup for red buttons -----------------------------------------------


def _red_button_popup(reason: ArchiveReason, data: dict[str, Any]) -> str | None:
    t = ArchiveFlowTemplates
    if reason == ArchiveReason.READY:
        if not data.get("has_negative_event", False):
            return t.popup_no_ready_reason()
    elif reason == ArchiveReason.AGE:
        if not data.get("age_out_of_range", False):
            return t.popup_age_normal()
    elif reason == ArchiveReason.CESAREAN:
        if not data.get("cesarean_too_many", False):
            return t.popup_cesarean_low()
    elif reason == ArchiveReason.NO_CHILDREN:  # noqa: SIM102
        if not data.get("no_children_flag", False):
            return t.popup_has_children()
    return None


# ---- reason text resolvers ------------------------------------------------


def _reason_texts(
    reason: ArchiveReason,
    data: dict[str, Any],
) -> tuple[str, str]:
    """Return (full_ru, full_uz) for the given reason."""
    t = ArchiveFlowTemplates
    if reason == ArchiveReason.READY:
        return str(data.get("neg_reason_ru", "")), str(data.get("neg_reason_uz", ""))
    if reason == ArchiveReason.AGE:
        return t.reason_age_ru(), t.reason_age_uz()
    if reason == ArchiveReason.CESAREAN:
        return t.reason_cesarean_ru(), t.reason_cesarean_uz()
    if reason == ArchiveReason.NO_CHILDREN:
        return t.reason_no_children_ru(), t.reason_no_children_uz()
    msg = f"Unexpected archive reason: {reason}"
    raise ValueError(msg)


def _reason_code(reason: ArchiveReason) -> str:
    if reason == ArchiveReason.READY:
        return "negative_event"
    return "auto_criteria"


def _criteria_list(reason: ArchiveReason) -> list[str]:
    if reason == ArchiveReason.AGE:
        return ["age_out_of_range"]
    if reason == ArchiveReason.CESAREAN:
        return ["cesarean_too_many"]
    if reason == ArchiveReason.NO_CHILDREN:
        return ["no_children"]
    return []


# ---- confirmation card builder -------------------------------------------


def _build_confirmation_keyboard() -> InlineKeyboardMarkup:
    t = ArchiveFlowTemplates
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                styled_button(
                    t.btn_confirm_yes(),
                    ArchiveConfirmCb(
                        action=ArchiveConfirmAction.YES,
                    ).pack(),
                    style="primary",
                ),
                styled_button(
                    t.btn_confirm_no(),
                    ArchiveConfirmCb(
                        action=ArchiveConfirmAction.NO,
                    ).pack(),
                    style="primary",
                ),
            ],
        ],
    )


async def _show_confirmation(  # noqa: PLR0913
    state: FSMContext,
    bot: Bot,
    card_fetcher: CardFetcher,
    *,
    contact_id: int,
    telegram_id: int,
    entry_msg_id: int,
    reason_code: str,
    full_ru: str,
    full_uz: str,
    criteria_matched: list[str],
    normalized_by_llm: bool,
    cli_msg_ids: list[int] | None = None,
) -> None:
    await state.update_data(
        confirm_reason_code=reason_code,
        confirm_full_ru=full_ru,
        confirm_full_uz=full_uz,
        confirm_criteria=criteria_matched,
        confirm_normalized_by_llm=normalized_by_llm,
    )
    if cli_msg_ids is not None:
        await state.update_data(cli_msg_ids=cli_msg_ids)
    await state.set_state(ArchiveFlowSG.confirming)

    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    header = _build_header(card)
    display_lang = _lang_var.get()
    reason_display = full_uz if display_lang == "uz" else full_ru
    prompt = ArchiveFlowTemplates.confirmation_prompt()
    escaped = _html.escape(reason_display)
    parts = [header]
    if reason_code == "negative_event":
        neg_event = find_last_negative_event(card.events)
        if neg_event:
            parts.append(
                render_neg_event_line(neg_event, lang=display_lang, coke=card.coke)
            )
        else:
            logger.warning(
                "neg_event_missing_at_confirmation",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
    else:
        parts.append(f"<blockquote expandable>{escaped}</blockquote>")
    parts.append(prompt)
    text = "\n\n".join(parts)

    if cli_msg_ids:
        confirm_msg = await bot.send_message(
            chat_id=telegram_id,
            text=text,
            reply_markup=_build_confirmation_keyboard(),
            parse_mode="HTML",
        )
        await state.update_data(confirmation_msg_id=confirm_msg.message_id)
    else:
        await edit_message(
            bot,
            chat_id=telegram_id,
            message_id=entry_msg_id,
            text=text,
            reply_markup=_build_confirmation_keyboard(),
            parse_mode="HTML",
        )
    logger.info(
        "archive_confirmation_shown",
        telegram_id=telegram_id,
        contact_id=contact_id,
        reason_code=reason_code,
    )


# ---- re-render preconfirm from fresh card --------------------------------


async def _rerender_preconfirm(
    cb: CallbackQuery,
    state: FSMContext,
    card: PotentialCardData,
) -> None:
    assert cb.from_user is not None
    assert cb.bot is not None

    neg_suggestion = build_negative_event_suggestion(card.events)
    has_neg = neg_suggestion is not None

    age_flag = is_age_out_of_range(card.contact)
    cesarean_flag = is_cesarean_too_many(card.contact)
    no_children_flag = is_no_children(card.contact)

    await state.update_data(
        has_negative_event=has_neg,
        neg_reason_ru=neg_suggestion.reason_ru if neg_suggestion else "",
        neg_reason_uz=neg_suggestion.reason_uz if neg_suggestion else "",
        age_out_of_range=age_flag,
        cesarean_too_many=cesarean_flag,
        no_children_flag=no_children_flag,
    )
    await state.set_state(ArchiveFlowSG.step0_suggestions)

    header = _build_header(card)
    prompt = ArchiveFlowTemplates.preconfirm_prompt()

    neg_event = find_last_negative_event(card.events)
    neg_line = (
        render_neg_event_line(neg_event, lang=_lang_var.get(), coke=card.coke)
        if neg_event
        else ""
    )
    parts = [header]
    if neg_line:
        parts.append(neg_line)
    parts.append(prompt)
    text = "\n\n".join(parts)

    data = await state.get_data()
    entry_msg_id = int(data["entry_msg_id"])
    kb = build_preconfirm_keyboard(
        has_negative_event=has_neg,
        age_out_of_range=age_flag,
        cesarean_too_many=cesarean_flag,
        no_children=no_children_flag,
    )
    await edit_message(
        cb.bot,
        chat_id=cb.from_user.id,
        message_id=entry_msg_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


# ---- consumer router: all handlers ----------------------------------------


def create_archive_flow_router() -> Router:  # noqa: C901, PLR0915
    text_config = TextInputLLMConfig(
        states=ArchiveFlowSG,
        entry_filter=_NeverEntry(),
        prompt_text=static_prompt(ActionPrompts.archive_custom_text),
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
    )
    parent = Router(name="archive_flow")
    parent.include_router(create_text_input_llm_router(text_config))

    # ---- Reason buttons on step0 ----

    @parent.callback_query(
        StateFilter(ArchiveFlowSG.step0_suggestions),
        ArchiveReasonCb.filter(),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_reason(
        cb: CallbackQuery,
        state: FSMContext,
        callback_data: ArchiveReasonCb,
        callback_answer: CallbackAnswer,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        reason = callback_data.reason

        if reason == ArchiveReason.BACK:
            await _handle_back(cb, state, card_fetcher, bot, settings)
            return

        if reason == ArchiveReason.CUSTOM:
            await _handle_custom(cb, state, bot, card_fetcher, settings)
            return

        data = await state.get_data()
        contact_id = int(data["contact_id"])

        popup = _red_button_popup(reason, data)
        if popup is not None:
            callback_answer.text = popup
            return

        full_ru, full_uz = _reason_texts(reason, data)
        await _show_confirmation(
            state,
            bot,
            card_fetcher,
            contact_id=contact_id,
            telegram_id=cb.from_user.id,
            entry_msg_id=int(data["entry_msg_id"]),
            reason_code=_reason_code(reason),
            full_ru=full_ru,
            full_uz=full_uz,
            criteria_matched=_criteria_list(reason),
            normalized_by_llm=False,
        )

    # ---- Text input SAVE → confirmation (not immediate archive) ----

    @parent.message(
        StateFilter(ArchiveFlowSG.waiting_input, ArchiveFlowSG.waiting_llm_review),
        F.text,
    )
    @inject
    async def on_input_save(
        msg: Message,
        state: FSMContext,
        process_manager: FromDishka[NormalizerProcessManager],
        bot: FromDishka[Bot],
        advisor: FromDishka[AdvisorContextSource],
    ) -> None:
        await start_cli_normalization(
            msg,
            state,
            bot,
            process_manager,
            event_context="archive the candidate",
            advisor=advisor,
        )

    @parent.callback_query(
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
        StateFilter(ArchiveFlowSG.waiting_llm_review),
    )
    @inject
    async def on_input_confirm(
        cb: CallbackQuery,
        state: FSMContext,
        process_manager: FromDishka[NormalizerProcessManager],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await handle_confirm_callback(cb, state, bot, process_manager)
        if ctx is None:
            return
        await _show_confirmation(
            state,
            bot,
            card_fetcher,
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            entry_msg_id=ctx.entry_msg_id,
            reason_code="manager_custom",
            full_ru=ctx.full_ru,
            full_uz=ctx.full_uz,
            criteria_matched=[],
            normalized_by_llm=True,
            cli_msg_ids=ctx.cli_msg_ids,
        )

    # ---- Confirmation [✅ Да] ----

    @parent.callback_query(
        StateFilter(ArchiveFlowSG.confirming),
        ArchiveConfirmCb.filter(F.action == ArchiveConfirmAction.YES),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_confirm_yes(  # noqa: PLR0913
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        archiver: FromDishka[ContactArchiver],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
        main_msg: FromDishka[MainMessageService],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        await state.clear()
        cli_msg_ids = list(data.get("cli_msg_ids", []))
        confirmation_msg_id = int(data.get("confirmation_msg_id", 0))
        delete_ids = [i for i in [confirmation_msg_id, *cli_msg_ids] if i]
        # Bug 7: deletion moved INTO the helper, AFTER the answer fires.
        await _archive_and_render(
            cb=cb,
            bot=bot,
            archiver=archiver,
            card_fetcher=card_fetcher,
            callback_answer=callback_answer,
            settings=settings,
            session=session,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            telegram_id=cb.from_user.id,
            contact_id=int(data["contact_id"]),
            entry_msg_id=int(data["entry_msg_id"]),
            reason_code=str(data["confirm_reason_code"]),
            criteria_matched=list(data.get("confirm_criteria", [])),
            original_lang=str(data.get("source_lang", "ru")),
            normalized_by_llm=bool(data.get("confirm_normalized_by_llm", False)),
            full_ru=str(data.get("confirm_full_ru", "")),
            full_uz=str(data.get("confirm_full_uz", "")),
            delete_ids=delete_ids,
        )

    # ---- Confirmation [❌ Нет] → back to preconfirm (DL-S17-3) ----

    @parent.callback_query(
        StateFilter(ArchiveFlowSG.confirming),
        ArchiveConfirmCb.filter(F.action == ArchiveConfirmAction.NO),
    )
    @inject
    async def on_confirm_no(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        cli_msg_ids = list(data.get("cli_msg_ids", []))
        confirmation_msg_id = int(data.get("confirmation_msg_id", 0))
        delete_ids = [i for i in [confirmation_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(cb.from_user.id, delete_ids)
        contact_id = int(data["contact_id"])
        contact_missing = False
        try:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id,
                telegram_id=cb.from_user.id,
            )
        except* ContactNotFoundError:
            contact_missing = True
        if contact_missing:
            logger.warning(
                "archive_confirm_no_contact_not_found",
                telegram_id=cb.from_user.id,
                contact_id=contact_id,
            )
            return
        logger.info(
            "archive_confirm_no",
            telegram_id=cb.from_user.id,
            contact_id=contact_id,
        )
        await _rerender_preconfirm(cb, state, card)

    # ---- CANCEL on waiting_input → back to preconfirm ----

    @parent.callback_query(
        StateFilter(
            ArchiveFlowSG.waiting_input,
            ArchiveFlowSG.waiting_llm_review,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_text_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        contact_id = int(data["contact_id"])
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        await delete_cli_messages(cb.bot, cb.from_user.id, cli_msg_ids)
        contact_missing = False
        try:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id,
                telegram_id=cb.from_user.id,
            )
        except* ContactNotFoundError:
            contact_missing = True
        if contact_missing:
            logger.warning(
                "archive_text_cancel_contact_not_found",
                telegram_id=cb.from_user.id,
                contact_id=contact_id,
            )
            return
        logger.info(
            "archive_text_cancel",
            telegram_id=cb.from_user.id,
            contact_id=contact_id,
        )
        await _rerender_preconfirm(cb, state, card)

    return parent


# ---- helper: [◀ Назад] returns to main card ------------------------------


async def _handle_back(
    cb: CallbackQuery,
    state: FSMContext,
    card_fetcher: CardFetcher,
    bot: Bot,
    settings: FromDishka[Settings],
) -> None:
    assert cb.from_user is not None
    data = await state.get_data()
    telegram_id = cb.from_user.id
    contact_id = int(data.get("contact_id", 0))
    entry_msg_id = int(data.get("entry_msg_id", 0))
    await state.set_state(None)
    contact_missing = False
    try:
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* ContactNotFoundError:
        contact_missing = True
    if contact_missing:
        logger.warning(
            "archive_back_contact_not_found",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return
    fire_and_forget_card_render(
        bot,
        telegram_id,
        card,
        msg_id=entry_msg_id,
        webapp_url=settings.call.webapp_url,
    )


# ---- helper: [✏️ Своя] → text input flow --------------------------------


async def _handle_custom(
    cb: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    card_fetcher: CardFetcher,
    settings: FromDishka[Settings],
) -> None:
    assert cb.from_user is not None
    assert cb.bot is not None
    data = await state.get_data()
    entity_id = int(data["contact_id"])
    card = await card_fetcher.fetch_card(
        contact_id=entity_id,
        telegram_id=cb.from_user.id,
    )
    header_block = build_flow_screen_text(
        card=card,
    )
    prompt = ActionPrompts.archive_custom_text()
    text = f"{header_block}\n\n{prompt}"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                styled_button(
                    FlowPrompts.flow_cancel_label(),
                    FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                    style="primary",
                ),
            ],
        ],
    )
    await state.set_state(ArchiveFlowSG.waiting_input)
    await edit_message(
        cb.bot,
        chat_id=cb.from_user.id,
        message_id=int(data["entry_msg_id"]),
        text=text,
        reply_markup=kb,
    )


# ---- shared write + render helper -----------------------------------------


async def _archive_and_render(  # noqa: PLR0913
    *,
    cb: CallbackQuery,
    bot: Bot,
    archiver: ContactArchiver,
    card_fetcher: CardFetcher,
    callback_answer: CallbackAnswer,
    settings: Settings,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    main_msg: MainMessageService,
    telegram_id: int,
    contact_id: int,
    entry_msg_id: int,
    reason_code: str,
    criteria_matched: list[str],
    original_lang: str,
    normalized_by_llm: bool,
    full_ru: str = "",
    full_uz: str = "",
    delete_ids: list[int],
) -> None:
    try:
        await archiver.archive_contact(
            contact_id=contact_id,
            telegram_id=telegram_id,
            reason_code=reason_code,
            criteria_matched=criteria_matched,
            original_lang="uz" if original_lang == "uz" else "ru",
            normalized_by_llm=normalized_by_llm,
            full_ru=full_ru,
            full_uz=full_uz,
        )
    except ArchiveWriteError:
        logger.exception(
            "archive_write_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            reason_code=reason_code,
        )
        # Bug 7: answer the failure WHILE the confirmation card still exists,
        # then suppress the deferred duplicate. Keep the card (no delete) so the
        # trainee can retry.
        # A self-dismissing toast, never a modal (LOCKED §17, middleware.md §5).
        await cb.answer(MainCardTemplates.popup_save_failed_retry(), show_alert=False)
        callback_answer.disable()
        contact_missing = False
        try:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
        except* ContactNotFoundError:
            contact_missing = True
        if contact_missing:
            return
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )
        return

    # Bug 7: answer [✅ Да] WHILE the confirmation card still exists, BEFORE the
    # repost deletes the source — then suppress the deferred auto-answer.
    await cb.answer(MainCardTemplates.popup_archived(), show_alert=False)
    callback_answer.disable()

    # The DB write is COMMITTED. Everything below is screen work, so a failure
    # here must page the error topic instead of dying quietly — otherwise the
    # manager keeps seeing a ghost card until he re-opens the list (§18).
    try:
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, delete_ids)

        ui = await session.get_ui_state(telegram_id)
        page_data = await fetch_list_preserving_ui(
            session, list_fetcher, telegram_id, ui
        )
        # Bug #1: re-post the list fresh at the bottom so it never sinks under a
        # leftover blanked CLI draft; this drops the old card message and posts
        # the list anew.
        await repost_list_fresh(
            bot,
            session,
            telegram_id=telegram_id,
            old_msg_id=entry_msg_id,
            clutter_msg_ids=[],
            text=build_list_text(page_data),
            kb=build_list_keyboard(page_data),
        )
        await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())
    except (TelegramAPIError, RedisError, asyncpg.PostgresError):
        # Transient/infra only — a bug must still propagate.
        logger.exception(
            "archive_post_commit_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return
    logger.info(
        "archive_navigated_to_list",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )


__all__ = [
    "ArchiveConfirmAction",
    "ArchiveConfirmCb",
    "ArchiveFlowSG",
    "ArchiveReason",
    "ArchiveReasonCb",
    "build_preconfirm_keyboard",
    "create_archive_flow_router",
    "enter_archive_flow",
]
