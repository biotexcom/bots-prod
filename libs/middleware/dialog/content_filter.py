"""ContentFilterMiddleware — single global instance with feature-registered rules.

Phase S9: replaced the per-router instances + `rules=None` block-all sentinel
with one message-level instance that all features register their FSM-state
content rules into at startup.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, TelegramObject

from libs.telegram.schedule_delete import schedule_delete

logger = structlog.get_logger(__name__)

_SERVICE_TYPES = frozenset({"pinned_message", "delete_chat_photo", "new_chat_photo"})


@dataclass(frozen=True, slots=True)
class ContentRule:
    """Rule for an FSM state. `allowed` is checked against `event.content_type`.

    `error_msg` is a zero-arg factory resolved at SEND time (inside the request),
    so the per-user language set by LangMiddleware is honored. Storing a bound
    `_t(ru, uz)` `@staticmethod` reference keeps the frozen dataclass hashable and
    equality-comparable by function identity (idempotent re-register still works).
    """

    allowed: frozenset[str]
    error_msg: Callable[[], str]


class ContentFilterMiddleware(BaseMiddleware):
    """Block message-events whose content type is not allowed for the current FSM state.

    Service messages and `/`-prefixed commands bypass before any state check.
    Then:
      - state is None  -> block with `default_msg`
      - state is set, rule found -> check `event.content_type in rule.allowed`
      - state is set, no rule    -> block with `default_msg` (same as state=None)

    Features register their <state, rule> pairs via `register()` during startup.
    """

    __slots__ = ("_default_msg", "_rules")

    def __init__(self, default_msg: Callable[[], str]) -> None:
        self._default_msg = default_msg
        self._rules: dict[str, ContentRule] = {}
        super().__init__()

    def register(self, state: str, rule: ContentRule) -> None:
        """Register a content rule for an FSM state.

        Idempotent on identical re-register. Raises ValueError on conflict
        (same state, different rule) so duplicate-but-divergent registrations
        surface at startup, not at runtime.
        """
        existing = self._rules.get(state)
        if existing is None:
            self._rules[state] = rule
            logger.debug("content_filter_rule_registered", state=state)
            return
        if existing == rule:
            logger.debug("content_filter_rule_already_registered", state=state)
            return
        raise ValueError(
            f"ContentFilterMiddleware: conflicting rule for state {state!r}: "
            f"existing={existing!r}, new={rule!r}"
        )

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        # The content filter is a DM/FSM-flow concept. Group surfaces (the lab
        # board) own their own guard (TopicGroupGuard); never block their text.
        if event.chat.type != "private":
            return await handler(event, data)

        # Telegram service messages (pinned message, chat-photo changes) are not
        # user content — let them through untouched.
        if event.content_type in _SERVICE_TYPES:
            return await handler(event, data)

        # Commands bypass FSM-state content filtering. /start, /help etc. are
        # how users initiate or reset interaction; they're handler-routed by
        # aiogram's Command filter regardless of FSM state. Blocking them here
        # would break /start onboarding and any future /command surface.
        text = event.text or event.caption or ""
        if text.startswith("/"):
            return await handler(event, data)

        state: FSMContext = data["state"]
        current_state = await state.get_state()

        if current_state is None:
            await self._block(event, self._default_msg)
            return None

        rule = self._rules.get(current_state)
        if rule is None:
            await self._block(event, self._default_msg)
            return None

        if event.content_type in rule.allowed:
            return await handler(event, data)

        await self._block(event, rule.error_msg)
        return None

    @staticmethod
    async def _block(event: Message, msg_factory: Callable[[], str]) -> None:
        """Resolve msg_factory() in-request (per _lang_var), reply, schedule_delete."""
        user_id = event.from_user.id if event.from_user else None
        # INFO: a content-block is a user-visible validation rejection and must
        # be reconstructable on prod (logging.md §4 — 100% behavioural capture).
        logger.info(
            "content_blocked",
            user_id=user_id,
            content_type=event.content_type,
        )
        reply = await event.answer(msg_factory())
        assert event.bot is not None
        schedule_delete(
            event.bot,
            event.chat.id,
            [event.message_id, reply.message_id],
        )
