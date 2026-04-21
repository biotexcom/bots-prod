"""Domain orchestration over libs.telegram.topics + RedisPotentialSession."""

from __future__ import annotations

from contextlib import suppress

import stamina
import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramRetryAfter,
    TelegramServerError,
)

from libs.telegram import topics as topic_api
from libs.telegram.protocols import TopicApi
from selection.common.constants import TOPIC_TITLE_RU
from selection.errors import TopicCreationError
from selection.repositories.redis_potential_session import RedisPotentialSession

logger = structlog.get_logger(__name__)

# Retryable errors for createForumTopic — per telegram-features error matrix:
#   TelegramRetryAfter   → 429 flood, wait retry_after, retry
#   TelegramServerError  → 5xx, exponential backoff, retry
#   TelegramNetworkError → transient timeout / SSL, retry
#   TelegramBadRequest   → some 400s are transient (rare) — retry then give up
# NOT retryable: TelegramForbiddenError (bot blocked),
# TelegramUnauthorizedError (token revoked).
_RETRYABLE_CREATE_ERRORS = (
    TelegramRetryAfter,
    TelegramServerError,
    TelegramNetworkError,
    TelegramBadRequest,
)


class PotentialTopicService:
    _bot: Bot
    _session: RedisPotentialSession
    _topics: TopicApi
    __slots__ = ("_bot", "_session", "_topics")

    def __init__(
        self,
        *,
        bot: Bot,
        session: RedisPotentialSession,
        topics: TopicApi = topic_api,  # type: ignore[assignment]
    ) -> None:
        self._bot = bot
        self._session = session
        self._topics = topics

    async def ensure_potential_topic(self, telegram_id: int) -> int:
        existing = await self._session.get_thread_id(telegram_id)
        if existing is not None:
            return existing

        # "Log OR raise, not both" (error-handling §3) — raise with `from e`,
        # caller logs once.
        thread_id: int | None = None
        try:
            async for attempt in stamina.retry_context(
                on=_RETRYABLE_CREATE_ERRORS,
                attempts=3,
                timeout=10,
                wait_initial=0.5,
                wait_max=4.0,
            ):
                with attempt:
                    thread_id = await self._topics.create_topic(
                        self._bot,
                        chat_id=telegram_id,
                        name=TOPIC_TITLE_RU,
                    )
        except _RETRYABLE_CREATE_ERRORS as e:
            raise TopicCreationError(
                "createForumTopic exhausted retries for ⭐ Потенциальные",
            ) from e

        assert thread_id is not None, "retry_context loop must set thread_id on success"
        await self._session.save_thread_id(telegram_id, thread_id)
        logger.info(
            "topic_created",
            telegram_id=telegram_id,
            thread_id=thread_id,
        )
        return thread_id

    async def hide_potential_if_empty(self, telegram_id: int) -> None:
        thread_id = await self._session.get_thread_id(telegram_id)
        if thread_id is None:
            return
        with suppress(
            TelegramBadRequest,
            TelegramNotFound,
            TelegramForbiddenError,
        ):
            await self._topics.hide_topic(
                self._bot,
                chat_id=telegram_id,
                thread_id=thread_id,
            )
        await self._session.clear_msg_id(telegram_id)
        logger.info(
            "topic_hidden",
            telegram_id=telegram_id,
            thread_id=thread_id,
        )

    async def refresh_potential_work_message(
        self,
        telegram_id: int,
    ) -> None:
        msg_id = await self._session.get_msg_id(telegram_id)
        if msg_id is None:
            return
        with suppress(
            TelegramBadRequest,
            TelegramNotFound,
            TelegramForbiddenError,
        ):
            await self._bot.delete_message(
                chat_id=telegram_id,
                message_id=msg_id,
            )
        await self._session.clear_msg_id(telegram_id)
        logger.info(
            "potential_work_message_refreshed",
            telegram_id=telegram_id,
            old_msg_id=msg_id,
        )
