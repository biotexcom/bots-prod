"""Generic single-step validated text-input engine (AD1 §3).

One validated text step rendered on the consumer's single living anchor
message. The consumer owns the anchor msg-id (its own flow key / FSM data)
and the terminal SAVE/CANCEL business; this engine only handles the linear
«valid → store → advance» transition and surfaces anchor loss.

The first prompt is rendered by the consumer's entry handler; the engine
renders only the screen shown AFTER a successful step (via `next_screen`).
"""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import structlog
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import InlineKeyboardMarkup, Message

from libs.telegram.autodelete import reply_and_autodelete
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)

type Screen = tuple[str, InlineKeyboardMarkup | None]
type NextScreen = Callable[[dict[str, Any]], Screen]


@dataclass(frozen=True, slots=True)
class StepValue:
    """Validator result: parsed value when `ok`, else bilingual error text."""

    ok: bool
    value: str


@dataclass(frozen=True, slots=True)
class TextStep:
    """One validated text-input step.

    `next_screen(data)` returns the (text, keyboard) rendered on the anchor
    after this step succeeds — receives the collected FSM data so dynamic
    screens (a confirm summary) and static field prompts are uniform.
    Required when `next_state` is set; ignored when `next_state` is None
    (terminal → `on_done`).
    """

    state: State
    validate: Callable[[str], StepValue]
    store_key: str
    next_state: State | None
    next_screen: NextScreen | None = None
    allowed: frozenset[str] = frozenset({"text"})

    def __post_init__(self) -> None:
        if self.next_state is not None and self.next_screen is None:
            msg = "next_screen is required when next_state is set"
            raise ValueError(msg)


def register_text_step(
    router: Router,
    step: TextStep,
    *,
    anchor: Callable[[int], Awaitable[int | None]],
    on_done: Callable[[int, dict[str, Any]], Awaitable[None]] | None = None,
    on_anchor_lost: Callable[[int], Awaitable[None]] | None = None,
) -> None:
    """Register the message handler for one `TextStep` on `router`.

    `anchor(telegram_id)` resolves the living anchor msg-id (None → the
    consumer's flow key expired → recovery). On valid input: store the value,
    delete the user's message, then advance (`next_state` + edit anchor via
    `next_screen`) or finish (`on_done`). On invalid input: a 3s self-deleting
    reply; the anchor prompt is untouched. Content-TYPE is enforced by the
    global ContentFilterMiddleware — the consumer registers a ContentRule per
    step state; this handler only matches `F.text`.

    Anchor loss (`anchor` → None): when `on_anchor_lost` is supplied the
    consumer owns the user-facing recovery (e.g. re-show the entry prompt);
    the no-callback path only logs ERROR (→ Telegram error topic) as a
    developer-visibility safety net, so a real consumer MUST pass
    `on_anchor_lost` to avoid a user-silent dead-end (logging.md §5).
    """

    @router.message(StateFilter(step.state), F.text)
    async def _on_text(message: Message, state: FSMContext) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        assert message.text is not None
        tid = message.from_user.id
        raw = message.text.strip()

        result = step.validate(raw)
        logger.info(
            "flow_step_input",
            state=step.state.state,
            content_type="text",
            ok=result.ok,
            telegram_id=tid,
        )

        if not result.ok:
            await reply_and_autodelete(message, result.value)
            return

        anchor_msg_id = await anchor(tid)
        if anchor_msg_id is None:
            # No silent dead-end (AD1-2 / logging.md §5).
            if on_anchor_lost is not None:
                await on_anchor_lost(tid)
            else:
                logger.error(
                    "flow_anchor_lost", state=step.state.state, telegram_id=tid
                )
            return

        with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
            await message.bot.delete_message(tid, message.message_id)

        await state.update_data({step.store_key: result.value})
        data = await state.get_data()

        if step.next_state is None:
            if on_done is not None:
                await on_done(tid, data)
            return

        await state.set_state(step.next_state)
        assert step.next_screen is not None  # guaranteed by __post_init__
        text, keyboard = step.next_screen(data)
        await edit_message(
            message.bot,
            chat_id=tid,
            message_id=anchor_msg_id,
            text=text,
            reply_markup=keyboard,
        )
