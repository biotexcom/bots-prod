"""Trainee card/batch rendering — pure presentation functions."""

from typing import TypedDict

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.errors import CallError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.templates import (
    BatchListTemplates,
    ContactCardTemplates,
)
from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.models.enums import CallResult
from call_bot.repositories.redis_session import RedisTraineeSession

logger = structlog.get_logger(__name__)

_DEFAULT_STATE = ContactState()  # shared immutable instance

# Combos where call button should NOT appear (spec: 📞=Нет)
_NO_CALL_COMBOS: frozenset[tuple[str, int]] = frozenset(
    {
        ("ANSWER", 16),
        ("FAIL", 1),
    }
)


def _show_call_after_result(state: str, cause: int) -> bool:
    """Determine if call button should appear after call result."""
    return (state, cause) not in _NO_CALL_COMBOS


class CardFlags(TypedDict):
    """UI flags for contact card rendering."""

    show_call: bool
    is_calling: bool
    show_back: bool
    has_result: bool
    result_text: str | None
    calling_text: str | None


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
    flags: CardFlags = {
        "show_call": False,
        "is_calling": False,
        "show_back": True,
        "has_result": False,
        "result_text": None,
        "calling_text": None,
    }

    # DONE states (result is set)
    if state.result is not None:
        flags["has_result"] = True
        flags["result_text"] = ContactCardTemplates.call_result_text(
            unitalk_state=state.result.value,
            seconds_talk=state.seconds_talk,
            cause=state.cause,  # type: ignore[arg-type]
        )
        flags["show_call"] = _show_call_after_result(state.result.value, state.cause)  # type: ignore[arg-type]
        return card_text, flags

    # ERROR state (before_call_error set, no result yet)
    if state.before_call_error is not None:
        show_call = state.before_call_error != CallError.WRONG_PHONE
        flags["has_result"] = True
        flags["result_text"] = ContactCardTemplates.call_error_text(
            state.before_call_error.value,
        )
        flags["show_call"] = show_call
        return card_text, flags

    # CALLING state (started_at set, waiting for result)
    if state.started_at is not None:
        flags["is_calling"] = True
        flags["show_back"] = False
        flags["calling_text"] = ContactCardTemplates.call_in_progress()
        return card_text, flags

    # INITIAL state — show call button
    flags["show_call"] = True
    return card_text, flags


def build_card_keyboard(contact_id: int, flags: CardFlags) -> InlineKeyboardMarkup:
    """Build inline keyboard for contact card based on flags."""
    rows: list[list[InlineKeyboardButton]] = []

    if flags.get("show_call"):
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
    if flags.get("is_calling"):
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
    if flags.get("show_back", True):
        rows.append(
            [
                InlineKeyboardButton(
                    text=ContactCardTemplates.btn_back(),
                    callback_data=TraineeAction(action="back").pack(),
                )
            ]
        )

    return InlineKeyboardMarkup(inline_keyboard=rows)


def _is_processed(state: ContactState) -> bool:
    """Contact is processed when no more calls will be made."""
    if state.before_call_error == CallError.WRONG_PHONE:
        return True
    if state.result is None:
        return False
    # NOMONEY = system error (no money on account), not a contact result
    return state.result != CallResult.NOMONEY


def contact_button_style(state: ContactState) -> str:
    """Map ContactState to Telegram button style.

    - "primary" (blue) — not called, calling, or NOMONEY (system error)
    - "success" (green) — reached (ANSWER)
    - "danger" (red) — not reached or WRONG_PHONE
    """
    if state.result is not None:
        if state.result == CallResult.NOMONEY:
            return "primary"  # system error, not contact's fault → blue
        return "success" if state.result == CallResult.ANSWER else "danger"
    if state.before_call_error == CallError.WRONG_PHONE:
        return "danger"
    return "primary"


class BatchFlags(TypedDict):
    """UI flags for batch list rendering."""

    count: int
    is_empty: bool
    all_processed: bool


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
    )

    parts = [text]
    if flags.get("calling_text"):
        parts.append(flags["calling_text"])
    if flags.get("result_text"):
        parts.append(flags["result_text"])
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
        kb = build_batch_keyboard(batch, states, flags["all_processed"])

    await _edit_or_send(bot, telegram_id, msg_id, text, kb, session)
