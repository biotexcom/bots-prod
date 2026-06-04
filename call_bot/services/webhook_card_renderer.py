"""Render the trainee's contact card after a Unitalk webhook.

Skip render when the trainee is in the potential tab or viewing a different
contact (`active_tab == "obzvon" AND current_contact_id == webhook.contact_id`).
State has been persisted to RedisCallState by the caller; the next card fetch
will pick it up.
"""

from __future__ import annotations

import asyncio

import asyncpg
import httpx
import stamina
import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramNetworkError
from redis.exceptions import RedisError

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.render_card import render_card
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.protocols import CardDataFetcher
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)


class WebhookCardRenderer:
    __slots__ = ("_bot", "_card_fetcher", "_main_msg", "_session", "_settings")

    _bot: Bot
    _card_fetcher: CardDataFetcher
    _main_msg: MainMessageService
    _session: RedisTraineeSession
    _settings: Settings

    def __init__(
        self,
        card_fetcher: CardDataFetcher,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        settings: Settings,
        main_msg: MainMessageService,
    ) -> None:
        self._card_fetcher = card_fetcher
        self._bot = bot
        self._session = trainee_session
        self._settings = settings
        self._main_msg = main_msg

    async def render_if_active(
        self, telegram_id: int, contact_id: int, *, with_timeout: float | None = None
    ) -> None:
        """No-op unless the trainee currently has this contact's card open."""
        active_tab, current = await self._session.get_active_tab_and_current_contact(
            telegram_id
        )
        if active_tab != "obzvon" or current != contact_id:
            logger.info(
                "webhook_render_skipped_inactive",
                telegram_id=telegram_id,
                contact_id=contact_id,
                active_tab=active_tab,
                current_contact_id=current,
            )
            return

        try:
            if with_timeout is not None:
                async with asyncio.timeout(with_timeout):
                    await self._render(telegram_id, contact_id)
            else:
                await self._render(telegram_id, contact_id)
        except TimeoutError:
            logger.warning(
                "webhook_render_timeout",
                telegram_id=telegram_id,
                contact_id=contact_id,
                timeout=with_timeout,
            )

    async def _render(self, telegram_id: int, contact_id: int) -> None:
        # `return` not allowed in except* — use a flag. Narrow to infra-level
        # exception types; TypeError/KeyError/AttributeError are programmer
        # bugs and must propagate to the FastAPI/TelegramErrorHandler boundary.
        data = None
        fetch_failed = False
        try:
            data = await self._card_fetcher.get_card_data(telegram_id, contact_id)
        except* ContactNotFoundError:
            logger.warning(
                "webhook_contact_not_found",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            fetch_failed = True
        except* (asyncpg.PostgresError, asyncpg.InterfaceError, RedisError):
            logger.exception(
                "webhook_card_fetch_infra_error",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            fetch_failed = True

        if fetch_failed or data is None:
            return

        # The Unitalk webhook has no live language signal (no Telegram update /
        # initData), so call_state.lang — captured from the manager's live
        # _lang_var at call time — is the ONLY legitimate language source here.
        # This is the single site allowlisted by test_render_lang_override_drift.
        _lang_var.set(data.call_state.lang)
        # Render is best-effort: webhook state is already persisted. Retry ONCE
        # on a transient TelegramNetworkError (TCP blip — connection reset /
        # timeout) via stamina; permanent errors (TelegramBadRequest, etc.) are
        # not retried. Exhausted network errors fall into the except below
        # (TelegramNetworkError is a TelegramAPIError). Programmer bugs propagate.
        try:
            async for attempt in stamina.retry_context(
                on=TelegramNetworkError,
                attempts=2,
                wait_initial=1.0,
                wait_max=1.0,
                wait_jitter=0.0,
            ):
                with attempt:
                    await render_card(
                        self._bot,
                        telegram_id,
                        data,
                        webapp_url=self._settings.call.webapp_url,
                    )
            await self._main_msg.sync_obzvon_anchor(telegram_id)
        except (TelegramAPIError, httpx.HTTPError, RedisError):
            logger.exception(
                "webhook_render_failed",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
