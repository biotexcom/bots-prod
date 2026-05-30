"""Add contact — phone check before webapp."""

from __future__ import annotations

import contextlib

import phonenumbers
import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_batch import fire_and_forget_batch_render
from call_bot.features.trainee.states import AddContactSG
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from libs.common.schedule_delete import schedule_delete
from libs.config import Settings
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)


def _cancel_btn() -> InlineKeyboardButton:
    return styled_button(
        BatchListTemplates.btn_cancel(),
        TraineeAction(action="cancel_add").pack(),
        style="primary",
    )


def _validate_phone(raw: str) -> str | None:
    t = BatchListTemplates
    if not raw.startswith("+"):
        return t.phone_no_plus()
    digits = raw[1:]
    if not digits.isdigit():
        return t.phone_not_digits()
    if len(digits) < 10 or len(digits) > 15:
        return t.phone_wrong_length()
    try:
        parsed = phonenumbers.parse(raw)
        if not phonenumbers.is_valid_number(parsed):
            return t.phone_invalid_country()
    except phonenumbers.NumberParseException:
        return t.phone_invalid_country()
    return None


async def handle_on_add_contact(
    *,
    bot: Bot,
    telegram_id: int,
    message_id: int,
    state: FSMContext,
    session: RedisTraineeSession,
    main_msg: MainMessageService,
) -> None:
    """Enter the add-contact flow: set the flag, prompt for a phone, block tabs
    (S60). Extracted for direct test invocation."""
    await state.set_state(AddContactSG.waiting_phone)
    await session.save_adding_contact(telegram_id, True)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=message_id,
        text=BatchListTemplates.phone_prompt(),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[_cancel_btn()]]),
    )
    await main_msg.set_anchor_block(
        telegram_id, blocked_tabs=frozenset({"potential", "qa"})
    )
    logger.info("add_contact_entered_blocked", telegram_id=telegram_id)


async def handle_on_cancel_add(
    *,
    bot: Bot,
    telegram_id: int,
    message_id: int,
    state: FSMContext,
    session: RedisTraineeSession,
    call_state: RedisCallState,
    main_msg: MainMessageService,
    settings: Settings,
) -> None:
    """Cancel the add-contact flow: clear FSM + the flag, reset the tab block to
    blue, re-render the list (S60). Extracted for direct test invocation."""
    await state.clear()
    await session.save_adding_contact(telegram_id, False)
    await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())
    batch = await session.get_batch(telegram_id)
    if batch is None:
        logger.warning("cancel_add_no_batch", tid=telegram_id)
        return
    states = await call_state.get_batch_states(telegram_id, batch)
    fire_and_forget_batch_render(
        bot,
        telegram_id,
        batch,
        states,
        message_id,
        webapp_url=settings.call.webapp_url,
    )
    logger.info("add_contact_cancelled_unblocked", telegram_id=telegram_id)


def create_add_contact_router() -> Router:
    router = Router(name="add_contact_flow")

    @router.callback_query(TraineeAction.filter(F.action == "add_contact"))
    @inject
    async def on_add_contact(
        callback: CallbackQuery,
        state: FSMContext,
        session: FromDishka[RedisTraineeSession],
        main_msg: FromDishka[MainMessageService],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        assert callback.message is not None
        await handle_on_add_contact(
            bot=callback.bot,
            telegram_id=callback.from_user.id,
            message_id=callback.message.message_id,
            state=state,
            session=session,
            main_msg=main_msg,
        )

    @router.message(StateFilter(AddContactSG.waiting_phone), F.text)
    @inject
    async def on_phone_input(
        msg: Message,
        state: FSMContext,
        phone_repo: FromDishka[ContactPhoneRepository],
        session: FromDishka[RedisTraineeSession],
        settings: FromDishka[Settings],
        bot: FromDishka[Bot],
    ) -> None:
        assert msg.from_user is not None
        assert msg.text is not None
        tid = msg.from_user.id
        raw = msg.text.strip()

        main_msg_id = await session.get_main_msg_id(tid)
        if main_msg_id is None:
            logger.warning("add_contact_no_main_msg", tid=tid)
            await state.clear()
            return

        error = _validate_phone(raw)
        if error is not None:
            reply = await msg.answer(error)
            schedule_delete(bot, tid, [msg.message_id, reply.message_id])
            return

        phone = raw.lstrip("+").replace(" ", "").replace("-", "")

        with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
            await bot.delete_message(tid, msg.message_id)

        owner = await phone_repo.find_owner_by_phone(phone)
        await state.clear()

        if owner is not None:
            owner_tid, owner_name = owner
            if owner_tid == tid:
                text = BatchListTemplates.phone_own()
            else:
                text = BatchListTemplates.phone_taken(owner_name)
            await edit_message(
                bot,
                chat_id=tid,
                message_id=main_msg_id,
                text=text,
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[_cancel_btn()]],
                ),
            )
            return

        create_btn = InlineKeyboardButton(
            text=BatchListTemplates.btn_create_contact(),
            web_app=WebAppInfo(
                url=f"{settings.call.webapp_url}/?phone={phone}",
            ),
            style="primary",
        )
        await edit_message(
            bot,
            chat_id=tid,
            message_id=main_msg_id,
            text=BatchListTemplates.phone_free(),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[_cancel_btn(), create_btn]],
            ),
        )

    @router.callback_query(TraineeAction.filter(F.action == "cancel_add"))
    @inject
    async def on_cancel_add(
        callback: CallbackQuery,
        state: FSMContext,
        session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        main_msg: FromDishka[MainMessageService],
        settings: FromDishka[Settings],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        assert callback.message is not None
        await handle_on_cancel_add(
            bot=callback.bot,
            telegram_id=callback.from_user.id,
            message_id=callback.message.message_id,
            state=state,
            session=session,
            call_state=call_state,
            main_msg=main_msg,
            settings=settings,
        )

    return router
