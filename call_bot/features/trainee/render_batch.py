"""Batch list rendering -- pure presentation functions."""

import asyncio

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_card import _edit_message
from call_bot.features.trainee.templates import BatchListTemplates
from libs.telegram.colored_button import styled_button
from call_bot.models.call_state import ContactState
from call_bot.models.enums import SYSTEM_ERRORS, CallError, CallResult
from call_bot.models.render_flags import BatchFlags

_DEFAULT_STATE = ContactState()  # shared immutable instance


def _is_processed(state: ContactState) -> bool:
    """Contact is processed when no more calls will be made.

    Disposition enforcement happens at the card level (back hidden until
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

    - "primary" (blue) -- not called, calling, or system error (NOMONEY/BUSYOUT)
    - "success" (green) -- reached (ANSWER)
    - "danger" (red) -- not reached or WRONG_PHONE
    """
    if state.result is not None:
        if state.result in SYSTEM_ERRORS:
            return "primary"  # system error, not contact's fault -> blue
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
    *,
    webapp_url: str = "",
) -> InlineKeyboardMarkup:
    """Build inline keyboard for batch list with colored buttons.

    Button text is just the number (1-10), no emoji icons.
    Colors: primary (blue), success (green), danger (red).
    """
    rows: list[list[InlineKeyboardButton]] = []

    if webapp_url:
        rows.append(
            [
                styled_button(
                    BatchListTemplates.btn_add_contact(),
                    TraineeAction(action="add_contact").pack(),
                    style="primary",
                )
            ]
        )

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


def empty_batch_content() -> tuple[str, InlineKeyboardMarkup]:
    """Empty-batch placeholder with a 🔄 Обновить button.

    Used by both /start (when load_batch raises BatchExhaustedError) and the
    tab-switch coordinator (when the trainee taps obzvon and the saved batch
    is empty) so the trainee always has a way to retry without a fresh /start.
    """
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=BatchListTemplates.btn_refresh_batch(),
                    callback_data=TraineeAction(action="refresh_batch").pack(),
                ),
            ],
        ],
    )
    return BatchListTemplates.batch_no_free_contacts(), kb


def build_batch_content(
    batch: list[int],
    states: dict[int, ContactState],
    *,
    webapp_url: str = "",
) -> tuple[str, InlineKeyboardMarkup]:
    """Pure: assemble (text, inline_kb) for the batch list. Reused everywhere."""
    if not batch:
        return empty_batch_content()
    text, flags = format_batch_text(batch, states)
    kb = build_batch_keyboard(batch, states, flags.all_processed, webapp_url=webapp_url)
    return text, kb


async def render_batch_list(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    *,
    webapp_url: str = "",
) -> None:
    """Render batch list. Requires pre-fetched data."""
    text, kb = build_batch_content(batch, states, webapp_url=webapp_url)
    await _edit_message(bot, telegram_id, msg_id, text, kb)


logger = structlog.get_logger(__name__)

_pending_batch_renders: set[asyncio.Task[None]] = set()


def _on_batch_render_done(task: asyncio.Task[None]) -> None:
    """Remove task from pending set and log exceptions."""
    _pending_batch_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_batch_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_batch_render(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    *,
    webapp_url: str = "",
) -> None:
    """Fire render_batch_list as a background task. Safe for fire-and-forget."""
    task = asyncio.create_task(
        render_batch_list(
            bot,
            telegram_id,
            batch,
            states,
            msg_id,
            webapp_url=webapp_url,
        ),
        name=f"batch-render-{telegram_id}",
    )
    _pending_batch_renders.add(task)
    task.add_done_callback(_on_batch_render_done)


async def drain_pending_batch_renders() -> None:
    """Await all pending background batch render tasks. For tests only."""
    if _pending_batch_renders:
        await asyncio.gather(*_pending_batch_renders, return_exceptions=True)
