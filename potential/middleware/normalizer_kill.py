"""Generic cancel-kill middleware — abort an in-flight Claude answer on cancel.

Process-per-question: a Claude process exists only WHILE an answer is being
computed (send()'s finally reaps it), so context bleed between flows is
structurally impossible. What remains is the Cancel-button safety net (design
§4.1 / §12.17 of the 2026-06-09 design): when a trainee cancels any
LLM-normalization flow (`fls:cancel`) mid-answer, the in-flight process is
killed immediately so the aborted answer stops burning tokens. The middleware
is GENERIC: it is constructed with the tuple of `ClaudeProcessManager` subtypes
to stop and resolves each from `data["dishka_container"]` at call time, so any
project (qa, future) can reuse it with its own manager set. `stop_background`
on an absent process is a no-op, so stopping every manager in the tuple is free
— no assumption about which one (if any) holds the live process.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, TelegramObject
from redis.exceptions import RedisError

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.engine.claude_process_manager import ClaudeProcessManager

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
            if container is None:
                # A wiring regression (middleware attached before Dishka setup)
                # would otherwise silently disable kill-on-cancel.
                logger.warning("normalizer_cancel_kill_no_container")
            elif event.from_user is not None:
                tid = event.from_user.id
                try:
                    for manager_type in self._manager_types:
                        manager = await container.get(manager_type)
                        manager.stop_background(tid, reason="cancel")
                        # Memory boundary «[◀ Отмена] at any point» (design §2.3):
                        # the cancelled note's session memory must not leak into
                        # the next normalization.
                        await manager.clear_memory(tid)
                    logger.info("normalizer_cancel_kill", tid=tid)
                except (ConnectionError, TimeoutError, RedisError):
                    # Graceful degradation (error-handling.md §5): the manager's
                    # Cancel must NEVER die over housekeeping — leftover memory
                    # expires by TTL and the next entry catch-all clears it.
                    logger.exception("normalizer_cancel_kill_failed", tid=tid)
        return await handler(event, data)

    @staticmethod
    def _is_cancel(callback_data: str | None) -> bool:
        # Prefix derived from the CallbackData class — hardcoding "fls:" here
        # would silently stop killing if the prefix ever changed.
        if not callback_data or not callback_data.startswith(
            f"{FlowStepCb.__prefix__}:"
        ):
            return False
        try:
            unpacked = FlowStepCb.unpack(callback_data)
        except (TypeError, ValueError):
            return False
        return unpacked.step is FlowStepAction.CANCEL
