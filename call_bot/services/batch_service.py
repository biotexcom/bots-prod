"""Batch service -- circular cursor-based contact delivery."""

import structlog

from call_bot.common.constants import BATCH_SIZE
from call_bot.errors import BatchExhaustedError
from call_bot.models.contact import Contact
from call_bot.repositories.protocols import ContactBatchReader

logger = structlog.get_logger(__name__)


class BatchService:
    """Delivers circular batches of contacts using cursor pagination."""

    __slots__ = ("_reader",)

    def __init__(self, reader: ContactBatchReader) -> None:
        self._reader = reader

    async def get_batch(self, last_contact_id: int | None) -> list[Contact]:
        """Get next batch starting after cursor. Wraps around at end.

        Args:
            last_contact_id: Cursor — ID of last contact from previous batch.
                None for first request (starts from beginning).

        Raises:
            BatchExhaustedError: No contacts in the database at all.
        """
        after_id = 0 if last_contact_id is None else last_contact_id
        contacts = await self._reader.get_batch_after(
            after_id=after_id,
            count=BATCH_SIZE,
        )
        # Wrap around: cursor reached the end → start from beginning
        if not contacts and last_contact_id:
            contacts = await self._reader.get_batch_after(
                after_id=0,
                count=BATCH_SIZE,
            )
        if not contacts:
            logger.warning("batch_exhausted")
            raise BatchExhaustedError
        logger.info("batch_delivered", count=len(contacts), after_id=after_id)
        return contacts

    async def calc_start_position(
        self,
        manager_index: int,
        manager_count: int,
    ) -> int:
        """Calculate starting contact_id for trainee spread.

        Distributes managers evenly across the contact pool.
        """
        if manager_count == 0:
            return 0
        total = await self._reader.count_all()
        if total == 0:
            return 0
        offset = (total // manager_count) * manager_index
        start_id = await self._reader.get_id_at_offset(offset)
        logger.info(
            "start_position_calculated",
            manager_index=manager_index,
            manager_count=manager_count,
            offset=offset,
            start_id=start_id,
        )
        return start_id
