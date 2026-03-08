"""Background call result poller — polls Unitalk history as webhook fallback."""

import asyncio
from datetime import UTC, datetime, timedelta

import httpx
import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from call_bot.common.active_pollers import (
    get_active_pollers,
    poller_done_callback,
    register_poller,
)
from call_bot.common.bg import get_bg_factory
from call_bot.config import Settings
from call_bot.errors import UnitalkError
from call_bot.services.protocols import CallHistoryReader, WebhookResultWriter

logger = structlog.get_logger(__name__)

_POLL_INTERVAL = 20  # seconds
_HISTORY_MARGIN = timedelta(minutes=1)


class CallPollerService:
    """Polls Unitalk call history until final result found.

    Used as webhook fallback — if webhook doesn't arrive,
    poller finds the result and writes to Redis + triggers card redraw.
    """

    __slots__ = ("_bot", "_history", "_settings", "_store")

    def __init__(
        self,
        history: CallHistoryReader,
        store: WebhookResultWriter,
        settings: Settings,
        bot: Bot,
    ) -> None:
        self._history = history
        self._store = store
        self._settings = settings
        self._bot = bot

    async def poll_until_result(
        self,
        *,
        phone: str,
        contact_id: int,
        telegram_id: int,
        call_initiated_at: float,
    ) -> None:
        """Poll Unitalk history in a loop until final call result found.

        Exits when: result found, task cancelled, or webhook already delivered.
        Writes result to Redis and triggers dialog redraw via BgManagerFactory.
        """
        date_from = datetime.fromtimestamp(call_initiated_at, tz=UTC) - _HISTORY_MARGIN
        date_from_str = date_from.strftime("%Y-%m-%d %H:%M:%S")

        logger.info(
            "poll_started",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )

        while True:
            await asyncio.sleep(_POLL_INTERVAL)

            date_to_str = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M:%S")

            try:
                entries = await self._history.get_call_history(
                    phone=phone,
                    date_from=date_from_str,
                    date_to=date_to_str,
                )
            except (UnitalkError, httpx.ConnectError, httpx.TimeoutException):
                logger.exception("poll_history_error", contact_id=contact_id)
                from call_bot.common.notify_error import notify_error_topic

                await notify_error_topic(
                    self._bot,
                    self._settings,
                    f"Poller history error: contact_id={contact_id}",
                )
                continue

            # Find matching call by meta "contact_id:telegram_id"
            expected_meta = f"{contact_id}:{telegram_id}"
            for entry in entries:
                if entry.meta != expected_meta:
                    continue

                # Check final status: state is not None AND seconds_full_time > 0
                if entry.state is None or entry.seconds_full_time <= 0:
                    logger.debug(
                        "poll_not_final",
                        contact_id=contact_id,
                        state=entry.state,
                        seconds_full_time=entry.seconds_full_time,
                    )
                    continue

                # Final result found
                logger.info(
                    "poll_result_found",
                    contact_id=contact_id,
                    unitalk_state=entry.state,
                    seconds_talk=entry.seconds_talk,
                )

                await self._store.store_result(
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                    unitalk_state=entry.state,
                    seconds_talk=entry.seconds_talk,
                )

                # Trigger dialog redraw
                try:
                    bg = get_bg_factory().bg(
                        bot=self._bot,
                        user_id=telegram_id,
                        chat_id=telegram_id,
                    )
                    await bg.update({})
                except (TelegramAPIError, KeyError, AttributeError):
                    logger.exception("poll_bg_update_failed", telegram_id=telegram_id)

                return

            logger.debug("poll_no_result", contact_id=contact_id)

    def ensure_polling(
        self,
        *,
        contact_id: int,
        phone: str,
        telegram_id: int,
        call_initiated_at: float,
    ) -> None:
        """Ensure a poller task is running for the given contact.

        Called by getter on every render. If poller already exists — noop.
        If not (first call or bot restart) — launches new poller task.
        """
        if contact_id in get_active_pollers():
            return

        task = asyncio.create_task(
            self.poll_until_result(
                phone=phone,
                contact_id=contact_id,
                telegram_id=telegram_id,
                call_initiated_at=call_initiated_at,
            ),
            name=f"poller:{contact_id}",
        )
        task.add_done_callback(poller_done_callback)
        register_poller(
            contact_id=contact_id,
            task=task,
            phone=phone,
            telegram_id=telegram_id,
        )
        logger.info("poller_launched", contact_id=contact_id)
