"""Batch list rendering -- pure presentation functions."""

import asyncio

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_card import _edit_message
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.models.call_state import ContactState
from call_bot.models.enums import TRASH_DISPOSITIONS, CallResult
from call_bot.models.render_flags import BatchFlags
from libs.telegram.colored_button import styled_button
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID

_DEFAULT_STATE = ContactState()  # shared immutable instance

# Disposition string values that paint the button red regardless of reachability.
_TRASH_VALUES: frozenset[str] = frozenset(d.value for d in TRASH_DISPOSITIONS)


def _is_processed(state: ContactState) -> bool:
    """Готово (processed) iff an итог (disposition) is set.

    Single source of truth used by every consumer: button colour
    (contact_button_style), the all-done flag (format_batch_text), the «Новый
    список» server guard, and the fresh-ad 📱 icon. A girl called without an
    итог stays NOT processed → blue → still in the list. Wrong phone is no
    longer special: it now receives a real bot-set итог (wrong_number) on the
    auto-trash path, so the disposition check covers it.
    """
    return state.disposition is not None


def contact_button_style(state: ContactState) -> str:
    """Map ContactState to a Telegram button style (explicit precedence).

    Top-down, first match wins:
      1. no итог yet                       -> "primary" (blue)
      2. итог is a trash disposition        -> "danger"  (red)
      3. reached (ANSWER) + non-trash итог  -> "success" (green)
      4. otherwise (not reached + итог)     -> "danger"  (red)

    Branch 1 reuses ``_is_processed`` so "готово" has a single definition.
    """
    if not _is_processed(state):
        return "primary"
    if state.disposition in _TRASH_VALUES:
        return "danger"
    if state.result == CallResult.ANSWER:
        return "success"
    return "danger"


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


def _next_batch_button(*, locked: bool = False) -> InlineKeyboardButton:
    """The single always-visible merged batch button (🔄 Новый список).

    Shared by the populated list (footer) and the empty-state placeholder so the
    label / callback action / style have one definition. When the obzvon is
    locked it turns red (danger) like every other obzvon button (Feature 2).
    """
    return InlineKeyboardButton(
        text=BatchListTemplates.btn_new_batch(),
        callback_data=TraineeAction(action="next_batch").pack(),
        style="danger" if locked else "primary",
    )


def build_batch_keyboard(
    batch: list[int],
    states: dict[int, ContactState],
    *,
    webapp_url: str = "",
    fresh_ad_ids: frozenset[int] = frozenset(),
    locked: bool = False,
) -> InlineKeyboardMarkup:
    """Build inline keyboard for batch list with colored buttons.

    Fresh ad leads (id in fresh_ad_ids AND not yet processed this session) show
    a 📱 custom-emoji icon; every other contact shows the 📇 card icon (no
    running number). Colour is normally contact_button_style; when `locked`
    (obzvon discipline gate, Feature 2) EVERY button is forced red (danger),
    overriding the F1 status colour — the icons (📇 / 📱) stay unchanged.
    """

    def _style(state: ContactState) -> str:
        return "danger" if locked else contact_button_style(state)

    rows: list[list[InlineKeyboardButton]] = []

    if webapp_url:
        rows.append(
            [
                styled_button(
                    BatchListTemplates.btn_add_contact(),
                    TraineeAction(action="add_contact").pack(),
                    style="danger" if locked else "primary",
                )
            ]
        )

    buttons: list[InlineKeyboardButton] = []
    for cid in batch:
        state = states.get(cid, _DEFAULT_STATE)
        cd = TraineeAction(action="contact", contact_id=cid).pack()
        if cid in fresh_ad_ids and not _is_processed(state):
            buttons.append(
                InlineKeyboardButton(
                    text=" ",  # non-empty placeholder; only the custom emoji shows
                    callback_data=cd,
                    style=_style(state),
                    icon_custom_emoji_id=TELEGRAM_EMOJI_ID,
                )
            )
        else:
            buttons.append(
                InlineKeyboardButton(
                    text="\U0001f4c7",  # 📇 — DB contact (numbering removed)
                    callback_data=cd,
                    style=_style(state),
                )
            )

    for i in range(0, len(buttons), 5):
        rows.append(buttons[i : i + 5])

    # Single merged batch button — ALWAYS visible. The handler dispatches on
    # list state (unprocessed → toast, all-done → new batch, empty → load).
    rows.append([_next_batch_button(locked=locked)])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def empty_batch_content(*, locked: bool = False) -> tuple[str, InlineKeyboardMarkup]:
    """Empty-batch placeholder with the single 🔄 Новый список button.

    Used by both /start (when load_batch raises BatchExhaustedError) and the
    tab-switch coordinator (when the trainee taps obzvon and the saved batch
    is empty) so the trainee always has a way to retry without a fresh /start.
    The merged next_batch handler loads a batch from this state (old refresh).
    """
    kb = InlineKeyboardMarkup(inline_keyboard=[[_next_batch_button(locked=locked)]])
    return BatchListTemplates.batch_empty(), kb


def build_batch_content(
    batch: list[int],
    states: dict[int, ContactState],
    *,
    webapp_url: str = "",
    fresh_ad_ids: frozenset[int] = frozenset(),
    locked: bool = False,
) -> tuple[str, InlineKeyboardMarkup]:
    """Pure: assemble (text, inline_kb) for the batch list. Reused everywhere."""
    if not batch:
        return empty_batch_content(locked=locked)
    text, _ = format_batch_text(batch, states)
    kb = build_batch_keyboard(
        batch,
        states,
        webapp_url=webapp_url,
        fresh_ad_ids=fresh_ad_ids,
        locked=locked,
    )
    return text, kb


async def render_batch_list(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    *,
    webapp_url: str = "",
    fresh_ad_ids: frozenset[int] = frozenset(),
    locked: bool = False,
) -> None:
    """Render batch list. Requires pre-fetched data."""
    text, kb = build_batch_content(
        batch,
        states,
        webapp_url=webapp_url,
        fresh_ad_ids=fresh_ad_ids,
        locked=locked,
    )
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
    fresh_ad_ids: frozenset[int] = frozenset(),
    locked: bool = False,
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
            fresh_ad_ids=fresh_ad_ids,
            locked=locked,
        ),
        name=f"batch-render-{telegram_id}",
    )
    _pending_batch_renders.add(task)
    task.add_done_callback(_on_batch_render_done)


async def drain_pending_batch_renders() -> None:
    """Await all pending background batch render tasks. For tests only."""
    if _pending_batch_renders:
        await asyncio.gather(*_pending_batch_renders, return_exceptions=True)
