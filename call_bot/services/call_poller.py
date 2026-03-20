"""Background call result poller — polls Unitalk history as webhook fallback."""

import asyncio
import time
from datetime import UTC, datetime, timedelta

import httpx
import structlog
from aiogram import Bot

from call_bot.common.active_pollers import (
    get_active_pollers,
    poller_done_callback,
    register_poller,
)
from call_bot.errors import UnitalkError
from call_bot.features.trainee.render import render_card
from call_bot.models.card_data import CardData
from call_bot.repositories.protocols import ContactByIdReader
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CallHistoryReader
from libs.common.notify_error import notify_error_topic
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)

_POLL_INTERVAL = 20  # seconds
_HISTORY_MARGIN = timedelta(minutes=1)
_SILENCE_TIMEOUT = 60  # 3 empty polls (60s) → call lost
_MAX_POLL_DURATION = 600  # 10 min — safety net for stuck API entries


class CallPollerService:
    """Polls Unitalk call history until final result found.

    Used as webhook fallback — if webhook doesn't arrive,
    poller finds the result and writes to Redis + renders card directly.
    """

    __slots__ = ("_bot", "_call_state", "_history", "_reader", "_session", "_settings")

    def __init__(
        self,
        history: CallHistoryReader,
        call_state: RedisCallState,
        reader: ContactByIdReader,
        session: RedisTraineeSession,
        settings: Settings,
        bot: Bot,
    ) -> None:
        self._history = history
        self._call_state = call_state
        self._reader = reader
        self._session = session
        self._settings = settings
        self._bot = bot

    async def _render_result(
        self, telegram_id: int, contact_id: int, lang: str,
    ) -> None:
        """Fetch card data and render after result stored.

        Best-effort: logs and swallows errors (result is already in Redis,
        trainee can see it on next interaction).
        """
        try:
            _lang_var.set(lang)
            contact = await self._reader.get_by_id(contact_id)
            state = await self._call_state.get_state(telegram_id, contact_id)
            msg_id = await self._session.get_msg_id(telegram_id)
            data = CardData(contact=contact, call_state=state, msg_id=msg_id)
            await render_card(self._bot, telegram_id, data, self._session)
        except Exception:
            logger.exception(
                "poll_render_failed",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )

    async def poll_until_result(
        self,
        *,
        phone: str,
        contact_id: int,
        telegram_id: int,
        call_initiated_at: float,
        lang: str,
    ) -> None:
        """Poll Unitalk history in a loop until final call result found.

        Two edge cases handled:
        1. Webhook didn't arrive — finds result via API, records + renders
        2. Call was lost — 60s silence → writes FAIL + renders
        """
        date_from = datetime.fromtimestamp(call_initiated_at, tz=UTC) - _HISTORY_MARGIN
        date_from_str = date_from.strftime("%Y-%m-%d %H:%M:%S")
        silence_since: float | None = None
        started = time.monotonic()

        logger.info(
            "poll_started",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )

        while True:
            await asyncio.sleep(_POLL_INTERVAL)

            # Safety net: max poll duration (stuck API entries)
            elapsed = time.monotonic() - started
            if elapsed >= _MAX_POLL_DURATION:
                logger.warning(
                    "poll_timeout",
                    contact_id=contact_id,
                    elapsed=elapsed,
                )
                await self._call_state.set_result(
                    telegram_id, contact_id, "FAIL", 0,
                )
                await self._render_result(telegram_id, contact_id, lang)
                return

            # Check if webhook already delivered result
            if await self._call_state.has_result(telegram_id, contact_id):
                logger.info("poll_webhook_delivered", contact_id=contact_id)
                # No render — webhook already rendered the card
                return

            date_to_str = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M:%S")

            try:
                entries = await self._history.get_call_history(
                    phone=phone,
                    date_from=date_from_str,
                    date_to=date_to_str,
                )
            except (UnitalkError, httpx.ConnectError, httpx.TimeoutException):
                logger.exception("poll_history_error", contact_id=contact_id)
                await notify_error_topic(
                    self._bot,
                    self._settings.call.topic_group_id,
                    self._settings.call.error_topic_id,
                    f"Poller history error: contact_id={contact_id}",
                )
                continue

            # Find matching call by meta "contact_id:telegram_id"
            expected_meta = f"{contact_id}:{telegram_id}"
            found_any = False
            for entry in entries:
                if entry.meta != expected_meta:
                    continue

                found_any = True

                # Not final yet (ringing or in progress)?
                if entry.state is None or entry.seconds_full_time <= 0:
                    logger.debug(
                        "poll_not_final",
                        contact_id=contact_id,
                        state=entry.state,
                    )
                    continue

                # Final result!
                logger.info(
                    "poll_result_found",
                    contact_id=contact_id,
                    unitalk_state=entry.state,
                    seconds_talk=entry.seconds_talk,
                )
                await self._call_state.set_result(
                    telegram_id, contact_id,
                    entry.state, entry.seconds_talk,
                )
                await self._render_result(telegram_id, contact_id, lang)
                return

            if found_any:
                # Entry exists but not final — reset silence
                silence_since = None
            elif silence_since is None:
                silence_since = time.monotonic()
            elif time.monotonic() - silence_since >= _SILENCE_TIMEOUT:
                # 60s silence → call lost
                logger.warning("poll_silence_timeout", contact_id=contact_id)
                await self._call_state.set_result(
                    telegram_id, contact_id, "FAIL", 0,
                )
                await self._render_result(telegram_id, contact_id, lang)
                return

    async def restore_active_pollers(self) -> None:
        """Scan Redis for trainee:calling:* keys and relaunch pollers.

        Called at bot startup to recover pollers that died during restart.
        """
        import json as _json

        cursor: int | bytes = b"0"
        restored = 0
        while True:
            cursor, keys = await self._call_state._redis.scan(
                cursor, match="trainee:calling:*", count=100,
            )
            for key in keys:
                key_str = key if isinstance(key, str) else key.decode()
                tid = int(key_str.removeprefix("trainee:calling:"))
                call_data: dict[str, str] = await self._call_state._redis.hgetall(  # type: ignore[misc]
                    f"trainee:call:{tid}"
                )
                for cid_str, raw in call_data.items():
                    data = _json.loads(raw)
                    if data.get("started_at") and not data.get("result"):
                        self.ensure_polling(
                            contact_id=int(cid_str),
                            phone=data["phone"],
                            telegram_id=tid,
                            call_initiated_at=data["started_at"],
                            lang="ru",
                        )
                        restored += 1
                        logger.info(
                            "poller_restored",
                            telegram_id=tid,
                            contact_id=cid_str,
                        )
            if cursor == 0 or cursor == b"0":
                break
        if restored:
            logger.info("pollers_restored_total", count=restored)

    def ensure_polling(
        self,
        *,
        contact_id: int,
        phone: str,
        telegram_id: int,
        call_initiated_at: float,
        lang: str,
    ) -> None:
        """Ensure a poller task is running for the given contact.

        If poller already exists — noop.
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
                lang=lang,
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
