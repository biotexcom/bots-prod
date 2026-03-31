"""Trainee card/batch rendering — pure presentation functions."""

from collections.abc import Callable

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.models.enums import CallError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.templates import (
    BatchListTemplates,
    ContactCardTemplates,
    DispositionTemplates,
)
from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.models.enums import SYSTEM_ERRORS, CallResult, Disposition
from call_bot.models.render_flags import BatchFlags, CardFlags
from call_bot.repositories.redis_session import RedisTraineeSession

logger = structlog.get_logger(__name__)

_DEFAULT_STATE = ContactState()  # shared immutable instance

# Combos where call button should NOT appear (spec: 📞=Нет)
_NO_CALL_COMBOS: frozenset[tuple[str, int]] = frozenset(
    {
        ("ANSWER", 16),
        ("FAIL", 1),
        ("FAIL", 41),
    }
)


def _show_call_after_result(state: str, cause: int) -> bool:
    """Determine if call button should appear after call result."""
    return (state, cause) not in _NO_CALL_COMBOS


def format_card_text(
    *,
    phone: str,
    name: str | None,
    city: str | None,
    age: int | None,
    height: int | None,
    weight: int | None,
    children_count: int | None,
    cesarean_count: str | None,
    blood_type: str | None,
    state: ContactState,
    disposition: Disposition | None = None,
) -> tuple[str, CardFlags]:
    """Build card text and UI flags from contact fields + call state."""
    card_text = ContactCardTemplates.contact_card(
        phone=phone,
        name=name,
        city=city,
        age=age,
        height=height,
        weight=weight,
        children_count=children_count,
        cesarean_count=cesarean_count,
        blood_type=blood_type,
    )

    # DONE states (result is set)
    if state.result is not None:
        result_text = ContactCardTemplates.call_result_text(
            unitalk_state=state.result.value,
            seconds_talk=state.seconds_talk,
            cause=state.cause,  # type: ignore[arg-type]
        )

        # Disposition already selected → show selected + back
        if disposition is not None:
            return card_text, CardFlags(
                has_result=True,
                result_text=result_text,
                selected_disposition=DispositionTemplates.selected_text(disposition),
                show_back=True,
            )

        # Non-system result, no disposition yet → show disposition buttons
        if state.result not in SYSTEM_ERRORS:
            is_answer = state.result == CallResult.ANSWER
            return card_text, CardFlags(
                has_result=True,
                result_text=result_text,
                show_disposition=True,
                disposition_type="answer" if is_answer else "not_reached",
                show_back=False,
            )

        # System error — show call + back (existing behavior)
        return card_text, CardFlags(
            has_result=True,
            result_text=result_text,
            show_call=_show_call_after_result(state.result.value, state.cause),  # type: ignore[arg-type]
        )

    # ERROR state (before_call_error set, no result yet)
    if state.before_call_error is not None:
        return card_text, CardFlags(
            has_result=True,
            result_text=ContactCardTemplates.call_error_text(
                state.before_call_error.value,
            ),
            show_call=state.before_call_error != CallError.WRONG_PHONE,
        )

    # CALLING state (started_at set, waiting for result)
    if state.started_at is not None:
        return card_text, CardFlags(
            is_calling=True,
            show_back=False,
            calling_text=ContactCardTemplates.call_in_progress(),
        )

    # INITIAL state — show call button
    return card_text, CardFlags(show_call=True)


def build_card_keyboard(contact_id: int, flags: CardFlags) -> InlineKeyboardMarkup:
    """Build inline keyboard for contact card based on flags."""
    if flags.show_disposition and flags.disposition_type:
        return build_disposition_keyboard(contact_id, flags.disposition_type)

    rows: list[list[InlineKeyboardButton]] = []

    if flags.show_call:
        rows.append(
            [
                InlineKeyboardButton(
                    text=ContactCardTemplates.btn_call(),
                    callback_data=TraineeAction(
                        action="call", contact_id=contact_id
                    ).pack(),
                )
            ]
        )
    if flags.is_calling:
        rows.append(
            [
                InlineKeyboardButton(
                    text=ContactCardTemplates.btn_refresh(),
                    callback_data=TraineeAction(
                        action="refresh", contact_id=contact_id
                    ).pack(),
                )
            ]
        )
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


def _is_processed(state: ContactState) -> bool:
    """Contact is processed when no more calls will be made.

    Disposition enforcement happens at the card level (◀️ hidden until
    disposition selected). By the time trainee returns to the batch list,
    the contact already has a disposition. No need to check it here.
    """
    if state.before_call_error == CallError.WRONG_PHONE:
        return True
    if state.result is None:
        return False
    return state.result not in SYSTEM_ERRORS


def contact_button_style(state: ContactState) -> str:
    """Map ContactState to Telegram button style.

    - "primary" (blue) — not called, calling, or system error (NOMONEY/BUSYOUT)
    - "success" (green) — reached (ANSWER)
    - "danger" (red) — not reached or WRONG_PHONE
    """
    if state.result is not None:
        if state.result in SYSTEM_ERRORS:
            return "primary"  # system error, not contact's fault → blue
        return "success" if state.result == CallResult.ANSWER else "danger"
    if state.before_call_error == CallError.WRONG_PHONE:
        return "danger"
    return "primary"


def format_batch_text(
    batch: list[int],
    states: dict[int, ContactState],
) -> tuple[str, BatchFlags]:
    """Build batch list header text and flags."""
    processed = sum(
        1 for cid in batch if _is_processed(states.get(cid, _DEFAULT_STATE))
    )
    all_processed = processed == len(batch)

    header = BatchListTemplates.batch_header(count=len(batch), processed=processed)

    return header, BatchFlags(
        count=len(batch),
        is_empty=False,
        all_processed=all_processed,
    )


def build_batch_keyboard(
    batch: list[int],
    states: dict[int, ContactState],
    all_processed: bool,
) -> InlineKeyboardMarkup:
    """Build inline keyboard for batch list with colored buttons.

    Button text is just the number (1-10), no emoji icons.
    Colors: primary (blue), success (green), danger (red).
    """
    rows: list[list[InlineKeyboardButton]] = []

    # Contact buttons in rows of 5
    for i in range(0, len(batch), 5):
        row = [
            InlineKeyboardButton(
                text=str(j),
                callback_data=TraineeAction(action="contact", contact_id=cid).pack(),
                style=contact_button_style(states.get(cid, _DEFAULT_STATE)),
            )
            for j, cid in enumerate(batch[i : i + 5], i + 1)
        ]
        rows.append(row)

    if all_processed:
        rows.append(
            [
                InlineKeyboardButton(
                    text=BatchListTemplates.btn_new_batch(),
                    callback_data=TraineeAction(action="new_batch").pack(),
                )
            ]
        )

    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _edit_or_send(
    bot: Bot,
    telegram_id: int,
    msg_id: int,
    text: str,
    kb: InlineKeyboardMarkup,
    session: RedisTraineeSession,
) -> None:
    """Edit existing message. If failed — send new and update msg_id in Redis."""
    try:
        await bot.edit_message_text(
            text,
            chat_id=telegram_id,
            message_id=msg_id,
            reply_markup=kb,
        )
        return
    except TelegramBadRequest as e:
        if "message is not modified" in str(e):
            return
        logger.warning("edit_failed_sending_new", telegram_id=telegram_id, error=str(e))
    except TelegramNotFound:
        logger.warning("message_not_found_sending_new", telegram_id=telegram_id)

    new_msg = await bot.send_message(telegram_id, text, reply_markup=kb)
    await session.save_msg_id(telegram_id, new_msg.message_id)


async def render_card(
    bot: Bot,
    telegram_id: int,
    data: CardData,
    session: RedisTraineeSession,
) -> None:
    """Render contact card. Requires pre-fetched CardData."""
    if data.msg_id is None:
        return

    text, flags = format_card_text(
        phone=data.contact.phone,
        name=data.contact.name,
        city=data.contact.city,
        age=data.contact.age,
        height=data.contact.height,
        weight=data.contact.weight,
        children_count=data.contact.children_count,
        cesarean_count=(
            str(data.contact.cesarean_count.value)
            if data.contact.cesarean_count
            else None
        ),
        blood_type=data.contact.blood_type,
        state=data.call_state,
        disposition=data.contact.disposition,
    )

    parts = [text]
    if flags.calling_text:
        parts.append(flags.calling_text)
    if flags.result_text:
        parts.append(flags.result_text)
    if flags.selected_disposition:
        parts.append(flags.selected_disposition)
    full_text = "\n\n".join(parts)

    kb = build_card_keyboard(data.contact.id, flags)
    await _edit_or_send(bot, telegram_id, data.msg_id, full_text, kb, session)


async def render_batch_list(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    session: RedisTraineeSession,
) -> None:
    """Render batch list. Requires pre-fetched data."""
    if not batch:
        text = BatchListTemplates.batch_empty()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
    else:
        text, flags = format_batch_text(batch, states)
        kb = build_batch_keyboard(batch, states, flags.all_processed)

    await _edit_or_send(bot, telegram_id, msg_id, text, kb, session)
