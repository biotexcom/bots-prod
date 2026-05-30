"""Batch service — atomic contact assignment + reconciliation."""

from operator import attrgetter

import structlog

from call_bot.common.constants import BATCH_SIZE
from call_bot.errors import BatchExhaustedError
from call_bot.models.batch_result import BatchResult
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
from call_bot.repositories.redis_session import RedisTraineeSession
from libs.common.ad_sources import is_ad_source
from libs.models.enums import ManagerRole
from libs.repositories.protocols import ManagerRoleReader

logger = structlog.get_logger(__name__)

_DEFAULT_STATE = ContactState()  # shared immutable instance


class BatchService:
    """Assigns contact batches and reconciles on session reset."""

    __slots__ = (
        "_assignment_fetcher",
        "_assignment_releaser",
        "_call_marker",
        "_call_state",
        "_manager_reader",
        "_reader",
    )

    def __init__(
        self,
        reader: ContactBatchReader,
        call_marker: ContactCallMarker,
        assignment_releaser: ContactAssignmentReleaser,
        assignment_fetcher: ContactAssignmentFetcher,
        call_state: RedisCallState,
        manager_reader: ManagerRoleReader,
    ) -> None:
        self._reader = reader
        self._call_marker = call_marker
        self._assignment_releaser = assignment_releaser
        self._assignment_fetcher = assignment_fetcher
        self._call_state = call_state
        self._manager_reader = manager_reader

    @staticmethod
    def fresh_ad_ids(contacts: list[Contact]) -> list[int]:
        """ids of contacts that are fresh ad leads (ad source, not yet called)."""
        return [
            c.id
            for c in contacts
            if is_ad_source(c.source) and c.ad_first_called_at is None
        ]

    @staticmethod
    async def persist_batch_result(
        session: RedisTraineeSession,
        telegram_id: int,
        result: BatchResult,
    ) -> tuple[list[int], frozenset[int]]:
        """Persist a built batch and its fresh-ad set together, return both.

        The batch and its fresh-ad set MUST be saved as a unit (a stale fresh-ad
        set would mis-badge the next batch). Returns (batch ids, fresh-ad id set)
        for the caller's render.
        """
        batch = [c.id for c in result.contacts]
        fresh = BatchService.fresh_ad_ids(result.contacts)
        await session.save_batch(telegram_id, batch, result.cursor)
        await session.save_batch_ad_fresh(telegram_id, fresh)
        return batch, frozenset(fresh)

    async def build_priority_batch(
        self,
        tg: int,
        after_id: int,
    ) -> BatchResult:
        """Two-step build: prepend fresh ad leads, keyset-fill the rest.

        cursor = max id of the NORMAL portion only (never a prepended ad lead).
        With no normal fill, the prior cursor (after_id) is preserved.
        """
        priority = await self._reader.assign_priority_batch(tg, BATCH_SIZE)
        remaining = BATCH_SIZE - len(priority)
        normal: list[Contact] = []
        if remaining > 0:
            normal = await self._reader.assign_batch(tg, remaining, after_id)
        cursor = max((c.id for c in normal), default=after_id)
        return BatchResult(contacts=priority + normal, cursor=cursor)

    async def get_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> BatchResult:
        """Atomically assign a batch (ad-priority first). Wraps around at end.

        Raises BatchExhaustedError if no contacts.
        """
        after_id = 0 if last_contact_id is None else last_contact_id
        result = await self.build_priority_batch(telegram_id, after_id)
        # Wrap around: cursor reached the end -> start from beginning
        if not result.contacts and last_contact_id:
            result = await self.build_priority_batch(telegram_id, 0)
        if not result.contacts:
            logger.warning("batch_exhausted", telegram_id=telegram_id)
            raise BatchExhaustedError
        logger.info(
            "batch_delivered",
            telegram_id=telegram_id,
            count=len(result.contacts),
            after_id=after_id,
        )
        return result

    async def load_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> BatchResult:
        """Load batch: resume existing or fetch new. Raises BatchExhaustedError."""
        resumed = await self.resume_batch(telegram_id)
        if resumed is not None:
            return resumed

        if last_contact_id is None:
            managers = await self._manager_reader.get_active_by_role(
                ManagerRole.TRAINEE,
            )
            managers_sorted = sorted(managers, key=attrgetter("id"))
            manager_index = next(
                i for i, m in enumerate(managers_sorted) if m.telegram_id == telegram_id
            )
            last_contact_id = await self.calc_start_position(
                manager_index=manager_index,
                manager_count=len(managers_sorted),
            )

        return await self.get_batch(
            telegram_id=telegram_id,
            last_contact_id=last_contact_id,
        )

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

    async def reconcile(self, telegram_id: int) -> int:
        """Check Redis for results of assigned contacts, mark called.

        Does NOT release remaining — returning trainee keeps her batch.
        SYSTEM_ERRORS excluded (not a contact result).
        Returns number of contacts marked as called.
        """
        assigned_ids = await self._assignment_fetcher.get_assigned_ids(telegram_id)
        if not assigned_ids:
            return 0

        # Single hmget for all assigned contacts
        states = await self._call_state.get_batch_states(telegram_id, assigned_ids)

        # Collect contacts with real call results (not system errors)
        updates: list[tuple[int, str, int | None]] = []
        for cid in assigned_ids:
            state = states.get(cid, _DEFAULT_STATE)
            if state.result is not None and state.result not in SYSTEM_ERRORS:
                updates.append((cid, state.result.value, state.cause))
            elif state.before_call_error == CallError.WRONG_PHONE:
                updates.append((cid, "WRONG_PHONE", None))

        if updates:
            await self._call_marker.mark_called_batch(updates)

        logger.info(
            "reconciled",
            telegram_id=telegram_id,
            marked=len(updates),
            remaining=len(assigned_ids) - len(updates),
        )
        return len(updates)

    async def resume_batch(self, telegram_id: int) -> BatchResult | None:
        """Resume a returning trainee's assigned batch.

        Fresh ad leads (source in AD_SOURCES, not yet called) float to the top;
        the rest keep id order. Tops up to BATCH_SIZE. cursor is the max id of
        the NORMAL portion (existing non-fresh-ad assigned + top-up), never a
        floated fresh ad lead.
        """
        existing = await self._assignment_fetcher.get_assigned_contacts(telegram_id)
        if not existing:
            return None

        def _is_fresh_ad(c: Contact) -> bool:
            return is_ad_source(c.source) and c.ad_first_called_at is None

        fresh_ad = [c for c in existing if _is_fresh_ad(c)]
        rest = [c for c in existing if not _is_fresh_ad(c)]
        ordered = fresh_ad + rest

        need = BATCH_SIZE - len(ordered)
        added: list[Contact] = []
        if need > 0:
            last_id = max((c.id for c in rest), default=0)
            added = await self._reader.assign_batch(telegram_id, need, last_id)
            if not added and last_id:
                added = await self._reader.assign_batch(telegram_id, need, 0)

        normal_ids = [c.id for c in rest] + [c.id for c in added]
        cursor = max(normal_ids, default=0)
        logger.info(
            "batch_resumed",
            telegram_id=telegram_id,
            existing=len(existing),
            added=len(added),
            fresh_ad=len(fresh_ad),
        )
        return BatchResult(contacts=ordered + added, cursor=cursor)

    async def release_and_get_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> BatchResult:
        """Release old assigned contacts, then assign new batch.

        Used by 'Новый список' button — trainee is done with current batch.
        """
        released = await self._assignment_releaser.release_assigned(telegram_id)
        if released:
            logger.info(
                "old_batch_released",
                telegram_id=telegram_id,
                released=released,
            )
        return await self.get_batch(telegram_id, last_contact_id)
