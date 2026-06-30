"""TraineeCardService — collects card display data from 4 sources."""

import asyncio

import asyncpg
import structlog

from apps.call_bot.models.archive_history import ArchiveHistory
from apps.call_bot.models.card_data import CardData
from apps.call_bot.repositories.protocols import (
    ContactArchiveHistoryReader,
    ContactByIdReader,
    ContactPhoneReader,
)
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession

logger = structlog.get_logger(__name__)


class TraineeCardService:
    """Collects card data from Contact repo + Redis + ContactPhones."""

    __slots__ = (
        "_archive_reader",
        "_call_state",
        "_phone_reader",
        "_reader",
        "_session",
    )

    def __init__(
        self,
        session: RedisTraineeSession,
        call_state: RedisCallState,
        reader: ContactByIdReader,
        phone_reader: ContactPhoneReader,
        archive_reader: ContactArchiveHistoryReader,
    ) -> None:
        self._session = session
        self._call_state = call_state
        self._reader = reader
        self._phone_reader = phone_reader
        self._archive_reader = archive_reader

    async def _safe_archive(self, contact_id: int) -> ArchiveHistory | None:
        """Fetch the archive-history block, degrading to None on infra failure.

        The block is decorative; a trash-lookup hiccup must never abort the card
        TaskGroup and blank the whole card. Swallowing its infra errors here
        keeps the four essential fetches — and the card — alive.
        """
        try:
            return await self._archive_reader.get_archive_history_by_contact(
                contact_id,
            )
        except (asyncpg.PostgresError, asyncpg.InterfaceError, TimeoutError):
            logger.exception("archive_history_lookup_failed", contact_id=contact_id)
            return None

    async def get_card_data(self, telegram_id: int, contact_id: int) -> CardData:
        """Fetch contact, call state, msg_id, phones, and archive in parallel."""
        async with asyncio.TaskGroup() as tg:
            contact_task = tg.create_task(self._reader.get_by_id(contact_id))
            state_task = tg.create_task(
                self._call_state.get_state(telegram_id, contact_id),
            )
            msg_id_task = tg.create_task(self._session.get_main_msg_id(telegram_id))
            phones_task = tg.create_task(
                self._phone_reader.get_by_contact_id(contact_id),
            )
            archive_task = tg.create_task(self._safe_archive(contact_id))
        return CardData(
            contact=contact_task.result(),
            call_state=state_task.result(),
            msg_id=msg_id_task.result(),
            phones=phones_task.result(),
            archive=archive_task.result(),
        )
