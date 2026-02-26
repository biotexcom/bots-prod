"""Batch service -- delivers contact batches to managers."""

import structlog

from call_bot.common.constants import BATCH_SIZE
from call_bot.errors import BatchExhaustedError
from call_bot.models.contact import Contact
from call_bot.services.protocols import ContactReader

logger = structlog.get_logger(__name__)


class BatchService:
    """Delivers a batch of contacts to a manager."""

    __slots__ = ("_reader",)

    def __init__(self, reader: ContactReader) -> None:
        self._reader = reader

    async def get_batch(self) -> list[Contact]:
        """Get next batch of new contacts.

        Raises BatchExhaustedError if no contacts available.
        """
        contacts = await self._reader.get_batch(BATCH_SIZE)
        if not contacts:
            logger.warning("batch_exhausted")
            raise BatchExhaustedError
        logger.info("batch_delivered", count=len(contacts))
        return contacts
