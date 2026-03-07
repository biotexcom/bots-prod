"""ContentFilterMiddleware — universal two-mode content filter.

Two modes:
- Block ALL (rules=None): blocks every message (trainee dialog sub-router)
- FSM rules (rules={...}): checks FSM state, applies matching content rule
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, TelegramObject

from call_bot.common.schedule_delete import schedule_delete

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ContentRule:
    """Rule for a specific FSM state."""

    allowed: frozenset[str]
    error_msg: str


class ContentFilterMiddleware(BaseMiddleware):
    """Block messages based on content type.

    - rules=None -> block ALL messages (trainee mode)
    - rules={state: ContentRule} -> FSM-based filtering (topic mode)
    """

    __slots__ = ("_default_msg", "_rules")

    def __init__(
        self,
        default_msg: str,
        rules: dict[str, ContentRule] | None = None,
    ) -> None:
        self._default_msg = default_msg
        self._rules = rules
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        # Block ALL mode
        if self._rules is None:
            await self._block(event, self._default_msg)
            return None

        # FSM rules mode
        state: FSMContext = data["state"]
        current_state = await state.get_state()

        # No FSM state -> block with default message
        if current_state is None:
            await self._block(event, self._default_msg)
            return None

        # No rule for this state -> pass through
        rule = self._rules.get(current_state)
        if rule is None:
            return await handler(event, data)

        # Check content type
        if event.content_type in rule.allowed:
            return await handler(event, data)

        # Wrong content type -> block with rule's error message
        await self._block(event, rule.error_msg)
        return None

    @staticmethod
    async def _block(event: Message, msg: str) -> None:
        """Reply with error and schedule_delete both messages."""
        user_id = event.from_user.id if event.from_user else None
        logger.debug(
            "content_blocked",
            user_id=user_id,
            content_type=event.content_type,
        )
        reply = await event.answer(msg)
        assert event.bot is not None
        schedule_delete(
            event.bot,
            event.chat.id,
            [event.message_id, reply.message_id],
        )
