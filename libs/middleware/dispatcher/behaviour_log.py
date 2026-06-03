"""BehaviourLogMiddleware — the single source of 100% behavioural capture.

Registered LAST in `get_global_middleware()` (on `dp.update.outer_middleware`,
ABOVE `ThrottleMiddleware`), so even throttled/spam clicks are captured.

Two-phase by design:
  ENTRY — resolve the currently-open contact (via an injected resolver) and bind
          `contact_id`, so EVERY downstream business event of this update is
          attributed to the girl.
  POST  — emit the raw inbound fact (`button_pressed` / `message_received`) and
          the outbound popup (`popup_shown`) AFTER the handler, when `manager_id`
          (bound by `ManagerAccessMiddleware`) and `contact_id` are in contextvars.

Handlers emit ONLY business events and NEVER raw-log buttons/messages — 100%
reconstruction relies on this central layer, not per-handler discipline.

The middleware is generic: it imports no feature code. The resolver (which knows
about `call_bot`/`potential` sessions) is built and injected by the composition
root (`main.py`), honouring the libs→features boundary.
"""

from __future__ import annotations

import itertools
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject, Update
from aiogram.utils.callback_answer import CallbackAnswer
from redis.exceptions import RedisError

logger = structlog.get_logger(__name__)

type ContactResolver = Callable[[int], Awaitable[int | None]]

# In-process monotonic sequence: gives a total order across captured events even
# when timestamps collide. Resets on restart (acceptable — flow_run_id + ts pin
# absolute time; seq pins intra-second order).
_seq = itertools.count(1)


class BehaviourLogMiddleware(BaseMiddleware):
    """Central raw capture: button_pressed / message_received / popup_shown."""

    __slots__ = ("_resolve_contact",)

    def __init__(self, resolve_open_contact: ContactResolver | None = None) -> None:
        self._resolve_contact = resolve_open_contact

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        user_id: int | None = user.id if user else None

        resolve = self._resolve_contact
        if user_id is not None and resolve is not None:
            await self._bind_contact_id(resolve, user_id)

        try:
            return await handler(event, data)
        finally:
            # POST-phase: manager_id is now bound (if the actor is a manager) and
            # contact_id was bound above — so the raw line is fully attributed.
            # Runs in `finally` so the triggering button/message is captured even
            # when the handler raises: the 100% guarantee must hold precisely on
            # the crash paths a developer most needs to reconstruct.
            self._emit(event, data)

    @staticmethod
    async def _bind_contact_id(resolve: ContactResolver, user_id: int) -> None:
        try:
            contact_id = await resolve(user_id)
        except (RedisError, OSError, ValueError):
            # Capture is a side-channel: a Redis blip — or a corrupt session
            # value (a non-numeric id → ValueError) — must never break the flow.
            logger.warning("contact_id_resolve_failed", exc_info=True)
            return
        if contact_id is not None:
            structlog.contextvars.bind_contextvars(contact_id=contact_id)

    @staticmethod
    def _emit(event: TelegramObject, data: dict[str, Any]) -> None:
        inbound = event.event if isinstance(event, Update) else event
        if isinstance(inbound, CallbackQuery):
            logger.info("button_pressed", callback_data=inbound.data, seq=next(_seq))
            answer = data.get("callback_answer")
            if isinstance(answer, CallbackAnswer) and answer.text:
                logger.info("popup_shown", text=answer.text)
        elif isinstance(inbound, Message):
            logger.info(
                "message_received",
                text=inbound.text or inbound.caption,
                content_type=inbound.content_type,
                seq=next(_seq),
            )
