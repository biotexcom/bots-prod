"""Public ad-intake handlers — entry, validated steps, confirm, submit, cancel."""

from __future__ import annotations

import contextlib
import html
from collections.abc import Awaitable, Callable

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.fsm.storage.base import BaseStorage, StorageKey
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    Message,
)
from dishka.integrations.aiogram import FromDishka, inject

from ad_telegram.features.intake.callbacks import AdCancel, AdEdit, AdStart, AdSubmit
from ad_telegram.features.intake.states import AdIntakeSG
from ad_telegram.features.intake.templates import AdIntakeTemplates as T
from ad_telegram.repositories.redis_ad_session import RedisAdSession
from ad_telegram.services.intake_service import IntakeService
from libs.common.autodelete import reply_and_autodelete
from libs.common.phone import parse_uz_phone
from libs.flows.text_step import StepValue, TextStep, register_text_step
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)

type Screen = tuple[str, InlineKeyboardMarkup | None]

_NAME_OK = frozenset(" -'")


# ---- keyboards -------------------------------------------------------------
def _greeting_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[styled_button(T.btn_start(), AdStart().pack())]]
    )


def _cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[styled_button(T.btn_cancel(), AdCancel().pack())]]
    )


def _summary_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [styled_button(T.btn_submit(), AdSubmit().pack())],
            [styled_button(T.btn_edit(), AdEdit(field="menu").pack())],
        ]
    )


def _edit_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                styled_button(T.btn_edit_name(), AdEdit(field="name").pack()),
                styled_button(T.btn_edit_age(), AdEdit(field="age").pack()),
            ],
            [styled_button(T.btn_edit_phone(), AdEdit(field="phone").pack())],
            [styled_button(T.btn_back(), AdEdit(field="back").pack())],
        ]
    )


# ---- screens ---------------------------------------------------------------
def _escaped_fields(data: dict[str, object]) -> tuple[str, int, str]:
    """HTML-escaped (name, age, phone) shared by summary + edit-menu screens.

    One place to escape — both screens render with parse_mode=HTML, so a missed
    escape here would be an injection hole.
    """
    return (
        html.escape(str(data["name"])),
        int(data["age"]),  # type: ignore[call-overload]
        html.escape(str(data["phone"])),
    )


def _summary_screen(data: dict[str, object]) -> Screen:
    name, age, phone = _escaped_fields(data)
    return (T.summary(name=name, age=age, phone=phone), _summary_kb())


def _age_prompt_screen(_data: dict[str, object]) -> Screen:
    return (T.ask_age(), _cancel_kb())


def _phone_prompt_screen(_data: dict[str, object]) -> Screen:
    return (T.ask_phone(), _cancel_kb())


# ---- validators ------------------------------------------------------------
def _validate_name(raw: str) -> StepValue:
    cleaned = raw.strip()
    letters = [c for c in cleaned if c.isalpha() or c in _NAME_OK]
    if (
        2 <= len(cleaned) <= 60
        and len(letters) == len(cleaned)
        and any(c.isalpha() for c in cleaned)
    ):
        return StepValue(ok=True, value=cleaned.title())
    return StepValue(ok=False, value=T.err_name())


def _validate_phone(raw: str) -> StepValue:
    e164 = parse_uz_phone(raw)
    if e164 is None:
        return StepValue(ok=False, value=T.err_phone())
    return StepValue(ok=True, value=e164)


# ---- greeting / recovery ---------------------------------------------------
async def _render_greeting(bot: Bot, tid: int, session: RedisAdSession) -> None:
    sent = await bot.send_message(
        tid, T.greeting(), reply_markup=_greeting_kb(), parse_mode="HTML"
    )
    await session.save_greeting(tid, sent.message_id)


async def _clear_fsm(storage: BaseStorage, bot: Bot, tid: int) -> None:
    key = StorageKey(bot_id=bot.id, chat_id=tid, user_id=tid)
    ctx = FSMContext(storage=storage, key=key)
    await ctx.set_state(None)


async def _resolve_anchor(
    session: RedisAdSession,
    on_anchor_lost: Callable[[int], Awaitable[None]],
    tid: int,
) -> int | None:
    """Live anchor msg id, or trigger recovery (re-greet) and return None.

    Shared by every handler that edits the anchor (age / edit-nav / submit):
    if the 24h anchor key expired mid-flow, recover instead of editing a
    vanished message.
    """
    anchor_id = await session.get_anchor(tid)
    if anchor_id is None:
        await on_anchor_lost(tid)
    return anchor_id


# ---- bespoke age handler (3 outcomes) --------------------------------------
async def _handle_age(
    message: Message,
    state: FSMContext,
    session: RedisAdSession,
    *,
    next_state: State,
    next_screen: Callable[[dict[str, object]], Screen],
    on_anchor_lost: Callable[[int], Awaitable[None]],
) -> None:
    assert message.from_user is not None
    assert message.bot is not None
    assert message.text is not None
    tid = message.from_user.id
    raw = message.text.strip()

    if not raw.isdigit():
        await reply_and_autodelete(message, T.err_age_not_number())
        logger.info("ad_lead_age_invalid", telegram_id=tid)
        return

    age = int(raw)
    if (anchor_id := await _resolve_anchor(session, on_anchor_lost, tid)) is None:
        return

    with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
        await message.bot.delete_message(tid, message.message_id)

    if not (18 <= age <= 38):
        await edit_message(
            message.bot,
            chat_id=tid,
            message_id=anchor_id,
            text=T.age_rejected(),
            reply_markup=None,
        )
        await state.set_state(AdIntakeSG.done)
        await session.clear_flow(tid)
        logger.info("ad_lead_rejected_age", telegram_id=tid, age=age)
        return

    await state.update_data(age=age)
    await state.set_state(next_state)
    data = await state.get_data()
    text, keyboard = next_screen(data)
    await edit_message(
        message.bot,
        chat_id=tid,
        message_id=anchor_id,
        text=text,
        reply_markup=keyboard,
    )
    logger.info("ad_lead_age_captured", telegram_id=tid)


def register_all(
    router: Router,
    *,
    bot: Bot,
    storage: BaseStorage,
    session: RedisAdSession,
) -> None:
    """Wire entry/steps/confirm/cancel/submit onto ``router``.

    ``bot``/``storage``/``session`` are APP-scope singletons captured at
    startup for the text-step anchor closures + recovery. Per-update handlers
    additionally take fresh deps via @inject.
    """

    async def anchor(tid: int) -> int | None:
        return await session.get_anchor(tid)

    async def on_anchor_lost(tid: int) -> None:
        await _clear_fsm(storage, bot, tid)
        await _render_greeting(bot, tid, session)
        logger.info("ad_anchor_lost_recovered", telegram_id=tid)

    # --- /start ---
    @router.message(Command("start"))
    @inject
    async def on_start(
        message: Message,
        state: FSMContext,
        session_dep: FromDishka[RedisAdSession],
    ) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        tid = message.from_user.id
        logger.info("ad_lead_started", telegram_id=tid)
        # /start ALWAYS shows the main greeting. The "already submitted" guard
        # lives on the «Оставить заявку» tap (on_begin), not here — so a fresh
        # /start is never a dead end.
        # best-effort: drop the previous greeting + anchor (Telegram only lets a
        # bot delete its own messages within ~48h; unrelated to the 24h key TTL)
        for old in (
            await session_dep.get_greeting(tid),
            await session_dep.get_anchor(tid),
        ):
            if old is not None:
                with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
                    await message.bot.delete_message(tid, old)
        await state.clear()
        await session_dep.clear_flow(tid)
        await _render_greeting(message.bot, tid, session_dep)

    # --- tap «📝 Оставить заявку» ---
    @router.callback_query(AdStart.filter())
    @inject
    async def on_begin(
        callback: CallbackQuery,
        state: FSMContext,
        session_dep: FromDishka[RedisAdSession],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        assert callback.message is not None
        tid = callback.from_user.id
        if await session_dep.is_submitted(tid):
            # Keep the greeting text intact — only drop its button — and send the
            # "already submitted" notice as a SEPARATE message below it.
            with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
                await callback.bot.edit_message_reply_markup(
                    chat_id=tid,
                    message_id=callback.message.message_id,
                    reply_markup=None,
                )
            await callback.bot.send_message(tid, T.already_submitted())
            await state.set_state(AdIntakeSG.done)
            return
        # remove the greeting button, open the anchor
        with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
            await callback.bot.edit_message_reply_markup(
                chat_id=tid, message_id=callback.message.message_id, reply_markup=None
            )
        # Re-persist THIS greeting message id: a prior cancel calls clear_flow,
        # which wipes the stored greeting id. Without re-saving here, a second
        # cancel would have no greeting to restore the «Оставить заявку» button
        # onto, leaving the user with no way back except a manual /start.
        await session_dep.save_greeting(tid, callback.message.message_id)
        sent = await callback.bot.send_message(
            tid, T.ask_name(), reply_markup=_cancel_kb()
        )
        await session_dep.save_anchor(tid, sent.message_id)
        await state.set_state(AdIntakeSG.waiting_name)

    # --- text steps (AD1 engine) ---
    register_text_step(
        router,
        TextStep(
            state=AdIntakeSG.waiting_name,
            validate=_validate_name,
            store_key="name",
            next_state=AdIntakeSG.waiting_age,
            next_screen=_age_prompt_screen,
        ),
        anchor=anchor,
        on_anchor_lost=on_anchor_lost,
    )
    register_text_step(
        router,
        TextStep(
            state=AdIntakeSG.waiting_phone,
            validate=_validate_phone,
            store_key="phone",
            next_state=AdIntakeSG.waiting_confirm,
            next_screen=_summary_screen,
        ),
        anchor=anchor,
        on_anchor_lost=on_anchor_lost,
    )
    register_text_step(
        router,
        TextStep(
            state=AdIntakeSG.editing_name,
            validate=_validate_name,
            store_key="name",
            next_state=AdIntakeSG.waiting_confirm,
            next_screen=_summary_screen,
        ),
        anchor=anchor,
        on_anchor_lost=on_anchor_lost,
    )
    register_text_step(
        router,
        TextStep(
            state=AdIntakeSG.editing_phone,
            validate=_validate_phone,
            store_key="phone",
            next_state=AdIntakeSG.waiting_confirm,
            next_screen=_summary_screen,
        ),
        anchor=anchor,
        on_anchor_lost=on_anchor_lost,
    )

    # --- age (bespoke, 2 registrations sharing _handle_age) ---
    @router.message(StateFilter(AdIntakeSG.waiting_age), F.text)
    @inject
    async def on_age_linear(
        message: Message,
        state: FSMContext,
        session_dep: FromDishka[RedisAdSession],
    ) -> None:
        await _handle_age(
            message,
            state,
            session_dep,
            next_state=AdIntakeSG.waiting_phone,
            next_screen=_phone_prompt_screen,
            on_anchor_lost=on_anchor_lost,
        )

    @router.message(StateFilter(AdIntakeSG.editing_age), F.text)
    @inject
    async def on_age_edit(
        message: Message,
        state: FSMContext,
        session_dep: FromDishka[RedisAdSession],
    ) -> None:
        await _handle_age(
            message,
            state,
            session_dep,
            next_state=AdIntakeSG.waiting_confirm,
            next_screen=_summary_screen,
            on_anchor_lost=on_anchor_lost,
        )

    # --- edit menu navigation ---
    @router.callback_query(AdEdit.filter(), StateFilter(AdIntakeSG.waiting_confirm))
    @inject
    async def on_edit_nav(
        callback: CallbackQuery,
        callback_data: AdEdit,
        state: FSMContext,
        session_dep: FromDishka[RedisAdSession],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        tid = callback.from_user.id
        if (
            anchor_id := await _resolve_anchor(session_dep, on_anchor_lost, tid)
        ) is None:
            return
        data = await state.get_data()
        field = callback_data.field
        if field == "menu":
            name, age, phone = _escaped_fields(data)
            await edit_message(
                callback.bot,
                chat_id=tid,
                message_id=anchor_id,
                text=T.edit_menu(name=name, age=age, phone=phone),
                reply_markup=_edit_menu_kb(),
            )
            return
        if field == "back":
            text, kb = _summary_screen(data)
            await edit_message(
                callback.bot,
                chat_id=tid,
                message_id=anchor_id,
                text=text,
                reply_markup=kb,
            )
            return
        _EDIT = {
            "name": (AdIntakeSG.editing_name, T.ask_name()),
            "age": (AdIntakeSG.editing_age, T.ask_age()),
            "phone": (AdIntakeSG.editing_phone, T.ask_phone()),
        }
        target_state, prompt = _EDIT[field]
        await state.set_state(target_state)
        await edit_message(
            callback.bot,
            chat_id=tid,
            message_id=anchor_id,
            text=prompt,
            reply_markup=_cancel_kb(),
        )

    # --- submit ---
    @router.callback_query(AdSubmit.filter(), StateFilter(AdIntakeSG.waiting_confirm))
    @inject
    async def on_submit(
        callback: CallbackQuery,
        state: FSMContext,
        session_dep: FromDishka[RedisAdSession],
        intake: FromDishka[IntakeService],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        tid = callback.from_user.id
        if (
            anchor_id := await _resolve_anchor(session_dep, on_anchor_lost, tid)
        ) is None:
            return
        data = await state.get_data()
        name = str(data["name"])
        try:
            outcome = await intake.submit(
                telegram_id=tid,
                name=name,
                age=int(data["age"]),
                phone_e164=str(data["phone"]),
            )
        except Exception:
            # No silent failure: tell her, log for the error topic, let her retry.
            logger.exception("ad_lead_submit_failed", telegram_id=tid)
            await edit_message(
                callback.bot,
                chat_id=tid,
                message_id=anchor_id,
                text=T.submit_failed(),
                reply_markup=_summary_kb(),
            )
            return

        esc_name = html.escape(name)
        if outcome.kind == "already_assigned":
            final = T.already_in_work(
                pseudonym=html.escape(outcome.manager_pseudonym or "")
            )
        elif outcome.manager_pseudonym:
            final = T.final_named(
                name=esc_name, pseudonym=html.escape(outcome.manager_pseudonym)
            )
        else:
            final = T.final_generic(name=esc_name)
        await edit_message(
            callback.bot,
            chat_id=tid,
            message_id=anchor_id,
            text=final,
            reply_markup=None,
        )
        await session_dep.set_submitted(tid)
        await session_dep.clear_flow(tid)
        await state.set_state(AdIntakeSG.done)
        logger.info(
            "ad_lead_submitted",
            telegram_id=tid,
            contact_id=outcome.contact_id,
            kind=outcome.kind,
        )

    # --- cancel WHILE editing a single field → back to the summary card ---
    # Registered BEFORE the generic on_cancel so aiogram's first-match-wins
    # routing reaches it for the editing_* states. Without this, cancelling a
    # field edit falls through to on_cancel and aborts the whole form.
    @router.callback_query(
        AdCancel.filter(),
        StateFilter(
            AdIntakeSG.editing_name,
            AdIntakeSG.editing_age,
            AdIntakeSG.editing_phone,
        ),
    )
    @inject
    async def on_cancel_edit(
        callback: CallbackQuery,
        state: FSMContext,
        session_dep: FromDishka[RedisAdSession],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        tid = callback.from_user.id
        if (
            anchor_id := await _resolve_anchor(session_dep, on_anchor_lost, tid)
        ) is None:
            return
        await state.set_state(AdIntakeSG.waiting_confirm)
        data = await state.get_data()
        text, kb = _summary_screen(data)
        await edit_message(
            callback.bot,
            chat_id=tid,
            message_id=anchor_id,
            text=text,
            reply_markup=kb,
        )
        logger.info("ad_lead_edit_cancelled", telegram_id=tid)

    # --- cancel (any active step) ---
    @router.callback_query(AdCancel.filter())
    @inject
    async def on_cancel(
        callback: CallbackQuery,
        state: FSMContext,
        session_dep: FromDishka[RedisAdSession],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        assert callback.message is not None
        tid = callback.from_user.id
        # delete the anchor Msg#2
        with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
            await callback.bot.delete_message(tid, callback.message.message_id)
        # restore the greeting button on Msg#1
        greeting_id = await session_dep.get_greeting(tid)
        if greeting_id is not None:
            with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
                await callback.bot.edit_message_reply_markup(
                    chat_id=tid, message_id=greeting_id, reply_markup=_greeting_kb()
                )
        await state.clear()
        await session_dep.clear_flow(tid)
        logger.info("ad_lead_cancelled", telegram_id=tid)

    # --- terminal catch-all: nudge + auto-clean post-final messages ---
    @router.message(StateFilter(AdIntakeSG.done))
    async def on_done_message(message: Message) -> None:
        assert message.from_user is not None
        # Reply with a short hint, then delete BOTH the hint and the user's
        # message after 3s — keeps the screen clean while still pointing the
        # user to /start instead of dead silence.
        await reply_and_autodelete(message, T.post_submit_hint())
        logger.info("ad_post_submit_message_nudged", telegram_id=message.from_user.id)
