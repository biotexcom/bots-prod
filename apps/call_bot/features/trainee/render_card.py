"""Contact card rendering -- pure presentation functions."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING

import stamina
import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from apps.call_bot.features.trainee.call_state_view import (
    pending_confirm_disposition,
    selected_disposition,
    show_call_after_disposition,
    show_call_after_result,
)
from apps.call_bot.features.trainee.callbacks import TraineeAction
from apps.call_bot.features.trainee.render_card_trash import render_trash_block
from apps.call_bot.features.trainee.templates import (
    ContactCardTemplates,
    DispositionTemplates,
)
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.card_data import CardData
from apps.call_bot.models.contact import Contact
from apps.call_bot.models.enums import (
    SYSTEM_ERRORS,
    TRASH_DISPOSITIONS,
    CallError,
    CallResult,
    Disposition,
)
from apps.call_bot.models.render_flags import CardFlags
from libs.models.age import display_age
from libs.telegram.edit_message import edit_message

if TYPE_CHECKING:
    from apps.call_bot.models.contact_phone import ContactPhone

logger = structlog.get_logger(__name__)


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
        age=display_age(contact),
        height=contact.height,
        weight=contact.weight,
        children_count=contact.children_count,
        cesarean_count=contact.cesarean_count,
        blood_type=contact.blood_type,
        phones=phones,
    )

    # DONE states (result is set)
    if call_state.result is not None:
        result_text = ContactCardTemplates.call_result_text(
            unitalk_state=call_state.result.value,
            seconds_talk=call_state.seconds_talk,
            cause=call_state.cause,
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
                show_call=show_call_after_disposition(disposition),
                show_edit=call_state.answered and disposition not in TRASH_DISPOSITIONS,
            )

        # Non-system result, no disposition yet -> bold header + buttons
        if call_state.result not in SYSTEM_ERRORS:
            pending = pending_confirm_disposition(call_state)
            if pending is not None:
                # Confirm card (obzvon-1 §4.6) — derived from the blob, so any
                # re-render (duplicate webhook, /start, restart) redraws it.
                return card_text, CardFlags(
                    has_result=True,
                    result_text=DispositionTemplates.confirm_question(pending),
                    confirm_disposition=pending,
                    show_back=False,
                )
            is_answer = call_state.result == CallResult.ANSWER
            return card_text, CardFlags(
                has_result=True,
                result_text=(
                    ContactCardTemplates.header_answered(call_state.seconds_talk)
                    if is_answer
                    else ContactCardTemplates.header_not_reached()
                ),
                show_disposition=True,
                disposition_type="answer" if is_answer else "not_reached",
                show_back=False,
            )

        # System error -- show call + back (existing behavior)
        return card_text, CardFlags(
            has_result=True,
            result_text=result_text,
            show_call=show_call_after_result(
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
            # explicit: every before-call error keeps an exit to the list
            show_back=True,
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
    if flags.confirm_disposition is not None:
        return _build_confirm_keyboard(contact_id, flags.confirm_disposition)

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
                style="primary",
            )
        )
    if flags.is_calling:
        row1.append(
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_refresh(),
                callback_data=TraineeAction(
                    action="refresh", contact_id=contact_id
                ).pack(),
                style="primary",
            )
        )
    if flags.show_edit and webapp_url:
        row1.append(
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_edit(),
                web_app=WebAppInfo(url=f"{webapp_url}/?contact_id={contact_id}"),
                style="primary",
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
                    style="primary",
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

# obzvon-1 §4.3: 7→4 merge — busy/phone_off/unavailable are LEGACY (enum keeps
# them for old rows + stale keyboards; see libs/models/enums.py).
_NOT_REACHED_BUTTONS: list[tuple[Disposition, Callable[[], str]]] = [
    (Disposition.NO_ANSWER, DispositionTemplates.btn_no_answer),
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
                    action="disp_ask",
                    contact_id=contact_id,
                    value=disp,
                ).pack(),
                style="primary",
            )
        ]
        for disp, text_fn in buttons
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _build_confirm_keyboard(
    contact_id: int,
    disposition: Disposition,
) -> InlineKeyboardMarkup:
    """[✅ Да | 🗑 Да, в корзину] over [◀ Нет] — ✅ re-uses the apply action."""
    yes_text = (
        DispositionTemplates.btn_confirm_yes_trash()
        if disposition in TRASH_DISPOSITIONS
        else DispositionTemplates.btn_confirm_yes()
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=yes_text,
                    callback_data=TraineeAction(
                        action="disposition",
                        contact_id=contact_id,
                        value=disposition,
                    ).pack(),
                    style="primary",
                )
            ],
            [
                InlineKeyboardButton(
                    text=DispositionTemplates.btn_confirm_no(),
                    callback_data=TraineeAction(
                        action="disp_back",
                        contact_id=contact_id,
                    ).pack(),
                    style="primary",
                )
            ],
        ]
    )


async def _edit_message(
    bot: Bot,
    telegram_id: int,
    msg_id: int,
    text: str,
    kb: InlineKeyboardMarkup,
) -> None:
    """Edit an existing bot message. Delegates to libs.telegram.edit_message."""
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
    )


def build_card_content(
    data: CardData,
    *,
    webapp_url: str = "",
) -> tuple[str, InlineKeyboardMarkup]:
    """Pure: assemble (full_text, inline_kb) from CardData."""
    text, flags = format_card_text(
        data.contact,
        data.call_state,
        selected_disposition(data.call_state),
        phones=data.phones,
    )
    parts = [text]
    if flags.calling_text:
        parts.append(flags.calling_text)
    if flags.result_text:
        parts.append(flags.result_text)
    if flags.selected_disposition:
        parts.append(flags.selected_disposition)
    archive_block = render_trash_block(data.archive)
    if archive_block:
        parts.append(archive_block)
    return (
        "\n\n".join(parts),
        build_card_keyboard(data.contact.id, flags, webapp_url=webapp_url),
    )


async def render_card(
    bot: Bot,
    telegram_id: int,
    data: CardData,
    *,
    webapp_url: str = "",
) -> None:
    """Render contact card. Requires pre-fetched CardData.

    §11.7: a transient TelegramNetworkError (Telegram timeout/connection blip) is
    retried a few times so the card self-heals instead of leaving a stale screen.
    A non-network error is not in `on=` → propagates as before; a persistent
    network failure propagates after the retries to the fire-and-forget callback,
    which logs `background_render_failed` once.
    """
    if data.msg_id is None:
        return
    full_text, kb = build_card_content(data, webapp_url=webapp_url)
    attempt = 0
    async for attempt_ctx in stamina.retry_context(
        on=TelegramNetworkError, attempts=3, wait_initial=0.5, wait_max=1.0
    ):
        with attempt_ctx:
            attempt += 1
            if attempt > 1:
                logger.warning(
                    "background_render_retry",
                    telegram_id=telegram_id,
                    attempt=attempt,
                )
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
    *,
    webapp_url: str = "",
) -> None:
    """Fire render_card as a background task. Safe for fire-and-forget."""
    task = asyncio.create_task(
        render_card(bot, telegram_id, data, webapp_url=webapp_url),
        name=f"render-{telegram_id}",
    )
    _pending_renders.add(task)
    task.add_done_callback(_on_render_done)


async def drain_pending_renders() -> None:
    """Await all pending background render tasks. For tests only."""
    if _pending_renders:
        await asyncio.gather(*_pending_renders, return_exceptions=True)
