"""Batch service — atomic contact assignment + reconciliation."""

import asyncio

import structlog

from call_bot.common.constants import BATCH_SIZE
from call_bot.errors import BatchExhaustedError
from call_bot.models.call_state import ContactState
from call_bot.models.contact import Contact
from call_bot.models.enums import SYSTEM_ERRORS, CallError
from call_bot.repositories.protocols import (
    ContactAssignmentFetcher,
    ContactAssignmentReleaser,
    ContactBatchReader,
    ContactCallMarker,
)
from call_bot.repositories.redis_call_state import RedisCallState

logger = structlog.get_logger(__name__)

_DEFAULT_STATE = ContactState()  # shared immutable instance


class BatchService:
    """Assigns contact batches and reconciles on session reset."""

    __slots__ = (
        "_assignment_fetcher",
        "_assignment_releaser",
        "_call_marker",
        "_call_state",
        "_reader",
    )

    def __init__(
        self,
        reader: ContactBatchReader,
        call_marker: ContactCallMarker,
        assignment_releaser: ContactAssignmentReleaser,
        assignment_fetcher: ContactAssignmentFetcher,
        call_state: RedisCallState,
    ) -> None:
        self._reader = reader
        self._call_marker = call_marker
        self._assignment_releaser = assignment_releaser
        self._assignment_fetcher = assignment_fetcher
        self._call_state = call_state

    async def get_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> list[Contact]:
        """Atomically assign BATCH_SIZE free contacts after cursor.

        Wraps around at end of table. Raises BatchExhaustedError if no contacts.
        """
        after_id = 0 if last_contact_id is None else last_contact_id
        contacts = await self._reader.assign_batch(telegram_id, BATCH_SIZE, after_id)
        # Wrap around: cursor reached the end -> start from beginning
        if not contacts and last_contact_id:
            contacts = await self._reader.assign_batch(telegram_id, BATCH_SIZE, 0)
        if not contacts:
            logger.warning("batch_exhausted", telegram_id=telegram_id)
            raise BatchExhaustedError
        logger.info(
            "batch_delivered",
            telegram_id=telegram_id,
            count=len(contacts),
            after_id=after_id,
        )
        return contacts

    async def calc_start_position(
        self,
        manager_index: int,
        manager_count: int,
    ) -> int:
        """Calculate starting contact_id for trainee spread.

        Returns start_id - 1 so that assign_batch(WHERE id > start_id)
        includes the contact at the computed offset.
        """
        if manager_count == 0:
            return 0
        total = await self._reader.count_all()
        if total == 0:
            return 0
        offset = (total // manager_count) * manager_index
        start_id = await self._reader.get_id_at_offset(offset)
        result = max(0, start_id - 1)
        logger.info(
            "start_position_calculated",
            manager_index=manager_index,
            manager_count=manager_count,
            start_id=result,
        )
        return result

    async def reconcile_and_release(self, telegram_id: int) -> int:
        """Check Redis for results of assigned contacts, mark called, release rest.

        Uses get_batch_states() for single hmget call instead of N get_state() calls.
        NOMONEY is excluded — system error, not a contact result.
        Returns number of contacts marked as called.
        """
        assigned_ids = await self._assignment_fetcher.get_assigned_ids(telegram_id)
        if not assigned_ids:
            return 0

        # Single hmget for all assigned contacts
        states = await self._call_state.get_batch_states(telegram_id, assigned_ids)

        # Collect contacts with real call results (not system errors)
        updates: list[tuple[int, str]] = []
        for cid in assigned_ids:
            state = states.get(cid, _DEFAULT_STATE)
            if state.result is not None and state.result not in SYSTEM_ERRORS:
                updates.append((cid, state.result.value))
            elif state.before_call_error == CallError.WRONG_PHONE:
                updates.append((cid, "WRONG_PHONE"))

        # Mark called (batch) + release remaining — independent, run in parallel
        async with asyncio.TaskGroup() as tg:
            if updates:
                tg.create_task(self._call_marker.mark_called_batch(updates))
            release_task = tg.create_task(
                self._assignment_releaser.release_assigned(telegram_id),
            )
        released = release_task.result()
        marked = len(updates)
        logger.info(
            "reconciled_and_released",
            telegram_id=telegram_id,
            marked=marked,
            released=released,
        )
        return marked
