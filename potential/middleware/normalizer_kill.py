"""Generic cancel-kill middleware — terminate normalizer CLI processes on cancel.

When a trainee cancels any LLM-normalization flow (`fls:cancel`), the warm
Claude process must die so it cannot bleed one contact's context into the next
flow (design §3.2.4). The middleware is GENERIC: it is constructed with the
tuple of `ClaudeProcessManager` subtypes to stop and resolves each from
`data["dishka_container"]` at call time, so any project (qa, future) can reuse
it with its own manager set. It loops over every given manager and kills any
live process for this tid; `stop_background` on a non-existent process is a
no-op, so killing managers that hold no warm process for this trainee is free.
A trainee may hold a warm process in more than one manager at once (e.g. a
Sonnet flow abandoned without cancel, then an Opus flow), so we never assume
only one is alive — every manager in the tuple is stopped.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, TelegramObject

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.services.claude_process_manager import ClaudeProcessManager

logger = structlog.get_logger(__name__)


class NormalizerKillMiddleware(BaseMiddleware):
    __slots__ = ("_manager_types",)

    def __init__(self, manager_types: tuple[type[ClaudeProcessManager], ...]) -> None:
        self._manager_types = manager_types
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, CallbackQuery) and self._is_cancel(event.data):
            container = data.get("dishka_container")
            if container is not None and event.from_user is not None:
                tid = event.from_user.id
                for manager_type in self._manager_types:
                    manager = await container.get(manager_type)
                    manager.stop_background(tid, reason="cancel")
                logger.info("normalizer_cancel_kill", tid=tid)
        return await handler(event, data)

    @staticmethod
    def _is_cancel(callback_data: str | None) -> bool:
        if not callback_data or not callback_data.startswith("fls:"):
            return False
        try:
            unpacked = FlowStepCb.unpack(callback_data)
        except (TypeError, ValueError):
            return False
        return unpacked.step is FlowStepAction.CANCEL
