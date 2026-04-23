"""Coordinator for webhook-triggered card re-render (Phase S5b).

Renders the contact card after CALL_END / CALL_ANSWER, but ONLY when the trainee
is actively viewing this contact's card (active_tab == "obzvon" AND
current_contact_id == webhook.contact_id). Otherwise: skip — state has been
persisted to RedisCallState; the next card fetch will pick it up.
"""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.render_card import render_card
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)


class WebhookCardRenderer:
    _bot: Bot
    _card_fetcher: CardDataFetcher
    _session: RedisTraineeSession
    _settings: Settings
    __slots__ = ("_bot", "_card_fetcher", "_session", "_settings")

    def __init__(
        self,
        card_fetcher: CardDataFetcher,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        settings: Settings,
    ) -> None:
        self._card_fetcher = card_fetcher
        self._bot = bot
        self._session = trainee_session
        self._settings = settings

    async def render_if_active(
        self, telegram_id: int, contact_id: int, *, with_timeout: float | None = None
    ) -> None:
        """No-op when trainee is in the potential tab or viewing a different contact."""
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

        if with_timeout is not None:
            async with asyncio.timeout(with_timeout):
                await self._render(telegram_id, contact_id)
        else:
            await self._render(telegram_id, contact_id)

    async def _render(self, telegram_id: int, contact_id: int) -> None:
        # `return` not allowed in except* — use a flag instead.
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
        except* Exception:
            logger.exception(
                "webhook_card_fetch_failed",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            fetch_failed = True

        if fetch_failed or data is None:
            return

        _lang_var.set(data.call_state.lang)
        try:
            await render_card(
                self._bot,
                telegram_id,
                data,
                webapp_url=self._settings.call.webapp_url,
            )
        except Exception:
            # Render is best-effort; webhook is idempotent for state, so we
            # don't want a render bug to trigger a webhook retry storm.
            logger.exception(
                "webhook_render_failed",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
