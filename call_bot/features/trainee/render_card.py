"""Contact card rendering -- pure presentation functions."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.templates import (
    ContactCardTemplates,
    DispositionTemplates,
)
from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.models.contact import Contact
from call_bot.models.enums import (
    SYSTEM_ERRORS,
    TRASH_DISPOSITIONS,
    CallError,
    CallResult,
    Disposition,
)
from call_bot.models.render_flags import CardFlags
from call_bot.repositories.redis_session import RedisTraineeSession

if TYPE_CHECKING:
    from call_bot.models.contact_phone import ContactPhone

logger = structlog.get_logger(__name__)

# Combos where call button should NOT appear (spec: 📞=Нет)
_NO_CALL_COMBOS: frozenset[tuple[str, int]] = frozenset(
    {
        ("ANSWER", 16),
        ("FAIL", 1),
        ("FAIL", 41),
    }
)

# Dispositions after which "📞 Позвонить" button should reappear
_CALL_AFTER_DISPOSITIONS: frozenset[Disposition] = frozenset(
    {
        Disposition.NOT_TALKED,
        Disposition.NO_AUDIO,
        Disposition.NO_ANSWER,
        Disposition.BUSY,
    }
)


def _show_call_after_result(state: str, cause: int) -> bool:
    """Determine if call button should appear after call result."""
    return (state, cause) not in _NO_CALL_COMBOS


def format_card_text(
    contact: Contact,
    call_state: ContactState,
    disposition: Disposition | None = None,
    *,
    phones: list[ContactPhone] | None = None,
) -> tuple[str, CardFlags]:
    """Build card text and UI flags from contact + call state."""
    card_text = ContactCardTemplates.contact_card(
        name=contact.name,
        city=contact.city,
        age=contact.age,
        height=contact.height,
        weight=contact.weight,
        children_count=contact.children_count,
        cesarean_count=(
            str(contact.cesarean_count) if contact.cesarean_count is not None else None
        ),
        blood_type=contact.blood_type,
        phones=phones,
    )

    # DONE states (result is set)
    if call_state.result is not None:
        result_text = ContactCardTemplates.call_result_text(
            unitalk_state=call_state.result.value,
            seconds_talk=call_state.seconds_talk,
            cause=call_state.cause,  # type: ignore[arg-type]
        )

        # Disposition already selected -> show selected + back (+ call for retryable)
        if disposition is not None:
            header_result = ContactCardTemplates.section_call_result()
            header_choice = ContactCardTemplates.section_your_choice()
            return card_text, CardFlags(
                has_result=True,
                result_text=f"{header_result}\n{result_text}",
                selected_disposition=f"{header_choice}\n{DispositionTemplates.selected_text(disposition)}",
                show_back=True,
                show_call=disposition in _CALL_AFTER_DISPOSITIONS,
                show_edit=call_state.answered and disposition not in TRASH_DISPOSITIONS,
            )

        # Non-system result, no disposition yet -> show disposition buttons
        if call_state.result not in SYSTEM_ERRORS:
            is_answer = call_state.result == CallResult.ANSWER
            return card_text, CardFlags(
                has_result=True,
                result_text=result_text,
                show_disposition=True,
                disposition_type="answer" if is_answer else "not_reached",
                show_back=False,
            )

        # System error -- show call + back (existing behavior)
        return card_text, CardFlags(
            has_result=True,
            result_text=result_text,
            show_call=_show_call_after_result(
                call_state.result.value,
                call_state.cause,  # type: ignore[arg-type]
            ),
        )

    # ERROR state (before_call_error set, no result yet)
    if call_state.before_call_error is not None:
        return card_text, CardFlags(
            has_result=True,
            result_text=ContactCardTemplates.call_error_text(
                call_state.before_call_error.value,
            ),
            show_call=call_state.before_call_error != CallError.WRONG_PHONE,
        )

    # CALLING state (started_at set, waiting for result)
    if call_state.started_at is not None:
        return card_text, CardFlags(
            is_calling=True,
            show_back=False,
            calling_text=ContactCardTemplates.call_in_progress(),
            show_edit=call_state.answered,
        )

    # INITIAL state -- show call button
    return card_text, CardFlags(show_call=True)


def build_card_keyboard(
    contact_id: int,
    flags: CardFlags,
    webapp_url: str = "",
) -> InlineKeyboardMarkup:
    """Build inline keyboard for contact card based on flags."""
    if flags.show_disposition and flags.disposition_type:
        return build_disposition_keyboard(contact_id, flags.disposition_type)

    rows: list[list[InlineKeyboardButton]] = []

    # Row 1: action buttons (call/refresh + edit in same row)
    row1: list[InlineKeyboardButton] = []
    if flags.show_call:
        row1.append(
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_call(),
                callback_data=TraineeAction(
                    action="call", contact_id=contact_id
                ).pack(),
            )
        )
    if flags.is_calling:
        row1.append(
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_refresh(),
                callback_data=TraineeAction(
                    action="refresh", contact_id=contact_id
                ).pack(),
            )
        )
    if flags.show_edit and webapp_url:
        row1.append(
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_edit(),
                web_app=WebAppInfo(url=f"{webapp_url}/?contact_id={contact_id}"),
            )
        )
    if row1:
        rows.append(row1)

    # Row 2: back
    if flags.show_back:
        rows.append(
            [
                InlineKeyboardButton(
                    text=ContactCardTemplates.btn_back(),
                    callback_data=TraineeAction(action="back").pack(),
                )
            ]
        )

    return InlineKeyboardMarkup(inline_keyboard=rows)


# Ordered button definitions per disposition type
_ANSWER_BUTTONS: list[tuple[Disposition, Callable[[], str]]] = [
    (Disposition.WANTS_PROGRAM, DispositionTemplates.btn_wants_program),
    (Disposition.THINKING, DispositionTemplates.btn_thinking),
    (Disposition.REJECTED, DispositionTemplates.btn_rejected),
    (Disposition.WRONG_GENDER, DispositionTemplates.btn_wrong_gender),
    (Disposition.NOT_TALKED, DispositionTemplates.btn_not_talked),
    (Disposition.NO_AUDIO, DispositionTemplates.btn_no_audio),
]

_NOT_REACHED_BUTTONS: list[tuple[Disposition, Callable[[], str]]] = [
    (Disposition.NO_ANSWER, DispositionTemplates.btn_no_answer),
    (Disposition.BUSY, DispositionTemplates.btn_busy),
    (Disposition.PHONE_OFF, DispositionTemplates.btn_phone_off),
    (Disposition.UNAVAILABLE, DispositionTemplates.btn_unavailable),
    (Disposition.BLOCKED, DispositionTemplates.btn_blocked),
    (Disposition.NOT_EXISTS, DispositionTemplates.btn_not_exists),
    (Disposition.WRONG_NUMBER, DispositionTemplates.btn_wrong_number),
]


def build_disposition_keyboard(
    contact_id: int,
    disposition_type: str,
) -> InlineKeyboardMarkup:
    """Build disposition button keyboard (one button per row)."""
    buttons = _ANSWER_BUTTONS if disposition_type == "answer" else _NOT_REACHED_BUTTONS
    rows = [
        [
            InlineKeyboardButton(
                text=text_fn(),
                callback_data=TraineeAction(
                    action="disposition",
                    contact_id=contact_id,
                    value=disp,
                ).pack(),
            )
        ]
        for disp, text_fn in buttons
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _edit_message(
    bot: Bot,
    telegram_id: int,
    msg_id: int,
    text: str,
    kb: InlineKeyboardMarkup,
) -> None:
    """Edit an existing bot message. If edit fails — log and return.

    No fallback send. If the trainee deleted the message or blocked the bot,
    the UI recovers on the next /start (which resets session + re-sends
    onboarding).

    TelegramNetworkError is intentionally NOT caught: transient, and the outer
    fire-and-forget callback already logs it via exc_info.
    """
    try:
        await bot.edit_message_text(
            text,
            chat_id=telegram_id,
            message_id=msg_id,
            reply_markup=kb,
            parse_mode="HTML",
        )
    except TelegramBadRequest as e:
        # aiogram 3.x does not expose a dedicated subclass for the
        # "message is not modified" case — it is a routine no-op when
        # text+keyboard are unchanged (e.g. duplicate refresh clicks),
        # so we detect it via message substring and log at debug to
        # avoid spamming TelegramErrorHandler.
        if "message is not modified" in str(e):
            logger.debug(
                "edit_message_not_modified",
                telegram_id=telegram_id,
                msg_id=msg_id,
            )
            return
        logger.warning(
            "edit_message_bad_request",
            telegram_id=telegram_id,
            msg_id=msg_id,
            error=str(e),
        )
    except TelegramNotFound:
        logger.warning(
            "edit_message_not_found",
            telegram_id=telegram_id,
            msg_id=msg_id,
        )
    except TelegramForbiddenError:
        logger.warning(
            "edit_message_forbidden",
            telegram_id=telegram_id,
            msg_id=msg_id,
        )


async def render_card(
    bot: Bot,
    telegram_id: int,
    data: CardData,
    session: RedisTraineeSession,
    *,
    webapp_url: str = "",
) -> None:
    """Render contact card. Requires pre-fetched CardData."""
    if data.msg_id is None:
        return

    text, flags = format_card_text(
        data.contact,
        data.call_state,
        data.contact.disposition,
        phones=data.phones,
    )

    parts = [text]
    if flags.calling_text:
        parts.append(flags.calling_text)
    if flags.result_text:
        parts.append(flags.result_text)
    if flags.selected_disposition:
        parts.append(flags.selected_disposition)
    full_text = "\n\n".join(parts)

    kb = build_card_keyboard(data.contact.id, flags, webapp_url=webapp_url)
    await _edit_message(bot, telegram_id, data.msg_id, full_text, kb)


_pending_renders: set[asyncio.Task[None]] = set()


def _on_render_done(task: asyncio.Task[None]) -> None:
    """Remove task from pending set and log exceptions."""
    _pending_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_render(
    bot: Bot,
    telegram_id: int,
    data: CardData,
    session: RedisTraineeSession,
    *,
    webapp_url: str = "",
) -> None:
    """Fire render_card as a background task. Safe for fire-and-forget."""
    task = asyncio.create_task(
        render_card(bot, telegram_id, data, session, webapp_url=webapp_url),
        name=f"render-{telegram_id}",
    )
    _pending_renders.add(task)
    task.add_done_callback(_on_render_done)


async def drain_pending_renders() -> None:
    """Await all pending background render tasks. For tests only."""
    if _pending_renders:
        await asyncio.gather(*_pending_renders, return_exceptions=True)
