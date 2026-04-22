"""CallTopicService — implements CallTopicEnsurer for the '📞 Обзвон' topic."""

from __future__ import annotations

import stamina
import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)

from call_bot.repositories.redis_session import RedisTraineeSession
from libs.i18n import _t
from libs.telegram import topics as topic_api
from libs.telegram.protocols import TopicApi
from potential.errors import TopicCreationError

logger = structlog.get_logger(__name__)

CALL_TOPIC_TITLE_RU = "📞 Обзвон"
CALL_TOPIC_TITLE_UZ = "📞 Qo'ng'iroqlar"


def _call_topic_title() -> str:
    """Localized topic title — uses `_lang_var` (set by LangMiddleware)."""
    return _t(ru=CALL_TOPIC_TITLE_RU, uz=CALL_TOPIC_TITLE_UZ)


_RETRYABLE_CREATE_ERRORS = (
    TelegramRetryAfter,
    TelegramServerError,
    TelegramNetworkError,
    TelegramBadRequest,
)


class CallTopicService:
    """Implements CallTopicEnsurer Protocol (libs/telegram/protocols.py).

    Mirrors PotentialTopicService but stores thread_id in RedisTraineeSession
    (shared hash with batch/msg_id, not the pot:session:{tid} namespace).
    """

    _bot: Bot
    _session: RedisTraineeSession
    _topics: TopicApi
    __slots__ = ("_bot", "_session", "_topics")

    def __init__(
        self,
        *,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        topics: TopicApi = topic_api,
    ) -> None:
        self._bot = bot
        self._session = trainee_session
        self._topics = topics

    async def ensure_call_topic(self, telegram_id: int) -> int:
        existing = await self._session.get_call_topic_thread_id(telegram_id)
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
                        name=_call_topic_title(),
                    )
        except _RETRYABLE_CREATE_ERRORS as e:
            raise TopicCreationError(
                "createForumTopic exhausted retries for 📞 Обзвон",
            ) from e

        assert thread_id is not None, "retry_context loop must set thread_id on success"
        await self._session.save_call_topic_thread_id(telegram_id, thread_id)
        logger.info(
            "call_topic_created",
            telegram_id=telegram_id,
            thread_id=thread_id,
        )
        return thread_id
