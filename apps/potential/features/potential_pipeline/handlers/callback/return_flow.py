"""Callback flow — S17b 3-button preconfirm + Yes/No confirmation card.

Wires the `[↩️ В обзвон]` flow:

  Step 0  -- preconfirm: fixed 3-button grid colored by history data.
             `[📋 Готовая]`, `[✏️ Своя]`, `[◀ Назад]`.
  Step 1  -- confirmation card: `[✅ Да]` → return, `[❌ Нет]` → back to
             preconfirm.
  Custom  -- `[✏️ Своя]` → CLI text normalization → confirmation card.

Routing: dispatched from `card.py::handle_pot_card_action` via the
`enter_return_flow` function.

`reason_code` mapping:
  * `negative_event` — picked the [📋 Готовая] button with history reason.
  * `manager_custom` — went through the manual text-input flow.

NO PII in logs: only event_id / contact_id / telegram_id / reason_code.
"""

from __future__ import annotations

import contextlib
import html as _html
from enum import StrEnum
from typing import Any, Literal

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
    InlineKeyboardMarkup,
    Message,
)
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import FromDishka
from dishka.integrations.aiogram import inject
from redis.asyncio import Redis
from redis.exceptions import RedisError

from apps.call_bot.services.main_message_service import MainMessageService
from apps.potential.errors import CallbackAlreadyReturned, CallbackQueueWriteError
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
from apps.potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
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
    ListPageFetcher,
    QueueReturner,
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
from libs.repositories.batch_cleanup import remove_contact_from_all_batches
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts, static_prompt

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound)


class CallbackFlowSG(StatesGroup):
    step0_suggestions = State()
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    confirming = State()


class ReturnReason(StrEnum):
    READY = "ready"
    CUSTOM = "custom"
    BACK = "back"


class ReturnReasonCb(CallbackData, prefix="rr"):
    reason: ReturnReason


class ReturnConfirmAction(StrEnum):
    YES = "y"
    NO = "n"


class ReturnConfirmCb(CallbackData, prefix="rrc"):
    action: ReturnConfirmAction


class _NeverEntry(Filter):
    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


# ---- 3-button preconfirm keyboard builder (S17b §3) ----------------------


def build_return_preconfirm_keyboard(
    *,
    has_negative_event: bool,
) -> InlineKeyboardMarkup:
    t = CallbackFlowTemplates
    ready_cb = ReturnReasonCb(reason=ReturnReason.READY).pack()
    label = t.label_ready_reason()
    if has_negative_event:
        ready_btn = styled_button(label, ready_cb, style="primary")
    else:
        ready_btn = styled_button(label, ready_cb, style="danger")
    custom_btn = styled_button(
        t.label_custom_reason(),
        ReturnReasonCb(reason=ReturnReason.CUSTOM).pack(),
        style="primary",
    )
    back_btn = styled_button(
        t.btn_cancel_label(),
        ReturnReasonCb(reason=ReturnReason.BACK).pack(),
        style="primary",
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [ready_btn, custom_btn],
            [back_btn],
        ],
    )


# ---- header builder (reuses archive_flow pattern) ------------------------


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


# ---- enter_return_flow: dispatched from card.py --------------------------


async def enter_return_flow(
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

    await state.update_data(
        contact_id=contact.id,
        entry_thread_id=getattr(callback.message, "message_thread_id", None) or 0,
        entry_msg_id=callback.message.message_id,
        source_lang=_lang_var.get(),
        neg_reason_ru=neg_suggestion.reason_ru if neg_suggestion else "",
        neg_reason_uz=neg_suggestion.reason_uz if neg_suggestion else "",
        has_negative_event=has_neg,
    )
    await state.set_state(CallbackFlowSG.step0_suggestions)

    header = _build_header(card)
    prompt = CallbackFlowTemplates.preconfirm_prompt()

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

    kb = build_return_preconfirm_keyboard(has_negative_event=has_neg)
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )
    logger.info(
        "callback_flow_entered",
        telegram_id=callback.from_user.id,
        contact_id=contact.id,
    )


# ---- popup for red button ------------------------------------------------


def _red_button_popup(reason: ReturnReason, data: dict[str, Any]) -> str | None:
    if reason == ReturnReason.READY and not data.get("has_negative_event", False):
        return CallbackFlowTemplates.popup_no_ready_reason()
    return None


# ---- confirmation card builder -------------------------------------------


def _build_confirmation_keyboard() -> InlineKeyboardMarkup:
    t = CallbackFlowTemplates
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                styled_button(
                    t.btn_confirm_yes(),
                    ReturnConfirmCb(
                        action=ReturnConfirmAction.YES,
                    ).pack(),
                    style="primary",
                ),
                styled_button(
                    t.btn_confirm_no(),
                    ReturnConfirmCb(
                        action=ReturnConfirmAction.NO,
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
    normalized_by_llm: bool,
    cli_msg_ids: list[int] | None = None,
) -> None:
    await state.update_data(
        confirm_reason_code=reason_code,
        confirm_full_ru=full_ru,
        confirm_full_uz=full_uz,
        confirm_normalized_by_llm=normalized_by_llm,
    )
    if cli_msg_ids is not None:
        await state.update_data(cli_msg_ids=cli_msg_ids)
    await state.set_state(CallbackFlowSG.confirming)

    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
    header = _build_header(card)
    display_lang = _lang_var.get()
    reason_display = full_uz if display_lang == "uz" else full_ru
    prompt = CallbackFlowTemplates.confirmation_prompt()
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
        "callback_confirmation_shown",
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

    await state.update_data(
        has_negative_event=has_neg,
        neg_reason_ru=neg_suggestion.reason_ru if neg_suggestion else "",
        neg_reason_uz=neg_suggestion.reason_uz if neg_suggestion else "",
    )
    await state.set_state(CallbackFlowSG.step0_suggestions)

    header = _build_header(card)
    prompt = CallbackFlowTemplates.preconfirm_prompt()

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
    kb = build_return_preconfirm_keyboard(has_negative_event=has_neg)
    await edit_message(
        cb.bot,
        chat_id=cb.from_user.id,
        message_id=entry_msg_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


# ---- consumer router: all handlers ----------------------------------------


def create_callback_flow_router() -> Router:  # noqa: C901, PLR0915
    text_config = TextInputLLMConfig(
        states=CallbackFlowSG,
        entry_filter=_NeverEntry(),
        prompt_text=static_prompt(ActionPrompts.return_custom_text),
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
    )
    parent = Router(name="callback_flow")
    parent.include_router(create_text_input_llm_router(text_config))

    # ---- Reason buttons on step0 ----

    @parent.callback_query(
        StateFilter(CallbackFlowSG.step0_suggestions),
        ReturnReasonCb.filter(),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_reason(
        cb: CallbackQuery,
        state: FSMContext,
        callback_data: ReturnReasonCb,
        callback_answer: CallbackAnswer,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        reason = callback_data.reason

        if reason == ReturnReason.BACK:
            await _handle_back(cb, state, card_fetcher, bot, settings=settings)
            return

        if reason == ReturnReason.CUSTOM:
            await _handle_custom(cb, state, bot, card_fetcher)
            return

        data = await state.get_data()
        contact_id = int(data["contact_id"])

        popup = _red_button_popup(reason, data)
        if popup is not None:
            callback_answer.text = popup
            return

        full_ru = str(data.get("neg_reason_ru", ""))
        full_uz = str(data.get("neg_reason_uz", ""))
        await _show_confirmation(
            state,
            bot,
            card_fetcher,
            contact_id=contact_id,
            telegram_id=cb.from_user.id,
            entry_msg_id=int(data["entry_msg_id"]),
            reason_code="negative_event",
            full_ru=full_ru,
            full_uz=full_uz,
            normalized_by_llm=False,
        )

    # ---- Text input SAVE → confirmation (not immediate return) ----

    @parent.message(
        StateFilter(CallbackFlowSG.waiting_input, CallbackFlowSG.waiting_llm_review),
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
            event_context="return to call queue",
            advisor=advisor,
        )

    @parent.callback_query(
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
        StateFilter(CallbackFlowSG.waiting_llm_review),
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
            normalized_by_llm=True,
            cli_msg_ids=ctx.cli_msg_ids,
        )

    # ---- Confirmation [✅ Да] ----

    @parent.callback_query(
        StateFilter(CallbackFlowSG.confirming),
        ReturnConfirmCb.filter(F.action == ReturnConfirmAction.YES),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_confirm_yes(  # noqa: PLR0913
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        queue_returner: FromDishka[QueueReturner],
        bot: FromDishka[Bot],
        redis: FromDishka[Redis],
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
        main_msg: FromDishka[MainMessageService],
        card_fetcher: FromDishka[CardFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        await state.clear()
        cli_msg_ids = list(data.get("cli_msg_ids", []))
        confirmation_msg_id = int(data.get("confirmation_msg_id", 0))
        delete_ids = [i for i in [confirmation_msg_id, *cli_msg_ids] if i]
        # Bug 7: deletion moved INTO the helper, AFTER the answer fires — a
        # deferred answer is dropped once the source confirmation card is gone.
        await _return_and_render(
            cb=cb,
            bot=bot,
            redis=redis,
            queue_returner=queue_returner,
            session=session,
            list_fetcher=list_fetcher,
            callback_answer=callback_answer,
            main_msg=main_msg,
            card_fetcher=card_fetcher,
            settings=settings,
            telegram_id=cb.from_user.id,
            contact_id=int(data["contact_id"]),
            entry_msg_id=int(data["entry_msg_id"]),
            reason_code=str(data["confirm_reason_code"]),
            original_lang="uz" if data.get("source_lang") == "uz" else "ru",
            normalized_by_llm=bool(data.get("confirm_normalized_by_llm", False)),
            previous_event_id=None,
            full_ru=str(data.get("confirm_full_ru", "")),
            full_uz=str(data.get("confirm_full_uz", "")),
            delete_ids=delete_ids,
        )

    # ---- Confirmation [❌ Нет] → back to preconfirm ----

    @parent.callback_query(
        StateFilter(CallbackFlowSG.confirming),
        ReturnConfirmCb.filter(F.action == ReturnConfirmAction.NO),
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
                "callback_confirm_no_contact_not_found",
                telegram_id=cb.from_user.id,
                contact_id=contact_id,
            )
            return
        logger.info(
            "callback_confirm_no",
            telegram_id=cb.from_user.id,
            contact_id=contact_id,
        )
        await _rerender_preconfirm(cb, state, card)

    # ---- CANCEL on waiting_input → back to preconfirm ----

    @parent.callback_query(
        StateFilter(
            CallbackFlowSG.waiting_input,
            CallbackFlowSG.waiting_llm_review,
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
                "callback_text_cancel_contact_not_found",
                telegram_id=cb.from_user.id,
                contact_id=contact_id,
            )
            return
        logger.info(
            "callback_text_cancel",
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
            "callback_back_contact_not_found",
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
    prompt = ActionPrompts.return_custom_text()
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
    await state.set_state(CallbackFlowSG.waiting_input)
    await edit_message(
        cb.bot,
        chat_id=cb.from_user.id,
        message_id=int(data["entry_msg_id"]),
        text=text,
        reply_markup=kb,
    )


# ---- shared write + render helper ----------------------------------------


async def _return_and_render(  # noqa: PLR0913
    *,
    cb: CallbackQuery,
    bot: Bot,
    redis: Redis,
    queue_returner: QueueReturner,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    callback_answer: CallbackAnswer,
    main_msg: MainMessageService,
    card_fetcher: CardFetcher,
    settings: Settings,
    telegram_id: int,
    contact_id: int,
    entry_msg_id: int,
    reason_code: str,
    original_lang: Literal["ru", "uz"],
    normalized_by_llm: bool,
    previous_event_id: int | None,
    full_ru: str = "",
    full_uz: str = "",
    delete_ids: list[int],
) -> None:
    try:
        await queue_returner.return_to_queue(
            contact_id=contact_id,
            telegram_id=telegram_id,
            reason_code=reason_code,
            original_lang=original_lang,
            normalized_by_llm=normalized_by_llm,
            previous_event_id=previous_event_id,
            full_ru=full_ru,
            full_uz=full_uz,
        )
    except CallbackAlreadyReturned:
        # She never moved — so the screen must not act as if she did. This
        # branch used to FALL THROUGH to the success tail: toast, screens
        # deleted, batch stripped, list re-posted. The whole screen lied.
        logger.info(
            "callback_return_to_queue_already_returned",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        await cb.answer(
            CallbackFlowTemplates.popup_already_returned(), show_alert=False
        )
        callback_answer.disable()
        await _rerender_card(
            bot,
            card_fetcher,
            telegram_id=telegram_id,
            contact_id=contact_id,
            entry_msg_id=entry_msg_id,
            settings=settings,
        )
        return
    except CallbackQueueWriteError:
        logger.exception(
            "callback_return_to_queue_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            reason_code=reason_code,
        )
        # Bug 7: answer the press explicitly (deferred answer is dropped after
        # the source message disappears); disable the deferred duplicate.
        # A self-dismissing toast, never a modal (LOCKED §17, middleware.md §5).
        await cb.answer(MainCardTemplates.popup_save_failed_retry(), show_alert=False)
        callback_answer.disable()
        await _rerender_card(
            bot,
            card_fetcher,
            telegram_id=telegram_id,
            contact_id=contact_id,
            entry_msg_id=entry_msg_id,
            settings=settings,
        )
        return

    # Bug 7: answer [✅ Да] WHILE the confirmation card still exists, BEFORE the
    # repost deletes the source — then suppress the deferred auto-answer.
    await cb.answer(MainCardTemplates.popup_returned_to_queue(), show_alert=False)
    callback_answer.disable()

    # The DB write is COMMITTED. Everything below is screen work, so a failure
    # here must page the error topic instead of dying quietly — otherwise the
    # manager keeps seeing a ghost card until he re-opens the list (§18).
    try:
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, delete_ids)

        await remove_contact_from_all_batches(redis, contact_id)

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
            "return_post_commit_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return
    logger.info(
        "callback_return_navigated_to_list",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )


async def _rerender_card(
    bot: Bot,
    card_fetcher: CardFetcher,
    *,
    telegram_id: int,
    contact_id: int,
    entry_msg_id: int,
    settings: Settings,
) -> None:
    """Repaint her card in place — the archive flow's failure shape (§16)."""
    contact_missing = False
    try:
        card = await card_fetcher.fetch_card(
            contact_id=contact_id, telegram_id=telegram_id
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


__all__ = [
    "CallbackFlowSG",
    "ReturnConfirmAction",
    "ReturnConfirmCb",
    "ReturnReason",
    "ReturnReasonCb",
    "build_return_preconfirm_keyboard",
    "create_callback_flow_router",
    "enter_return_flow",
]
