"""Generic single-step validated text-input engine (AD1 §3).

One validated text step rendered on the consumer's single living anchor
message. The consumer owns the anchor msg-id (its 24h flow key / FSM data)
and the terminal SAVE/CANCEL business; this engine only handles the linear
«valid → store → advance» transition and surfaces anchor loss.

The first prompt is rendered by the consumer's entry handler; the engine
renders only the screen shown AFTER a successful step (via `next_screen`).
"""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import structlog
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import InlineKeyboardMarkup, Message

from libs.common.autodelete import reply_and_autodelete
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
    allowed: frozenset[str] = field(default_factory=lambda: frozenset({"text"}))

    def __post_init__(self) -> None:
        if self.next_state is not None and self.next_screen is None:
            msg = "next_screen is required when next_state is set"
            raise ValueError(msg)
