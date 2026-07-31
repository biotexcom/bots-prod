"""ISP protocols for potential repos. Handlers depend on protocols, not classes."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

import asyncpg

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, FilterCategory
from apps.potential.models.report import ReportContactRow

if TYPE_CHECKING:
    from apps.potential.models.list_page import ContactRow


@runtime_checkable
class EventWriter(Protocol):
    """Write a single event."""

    async def append(
        self,
        *,
        contact_id: int,
        event_type: EventType,
        payload: dict[str, Any],
        created_by: int | None,
    ) -> int: ...


@runtime_checkable
class EventWriterOnConn(Protocol):
    """Write a single event on a caller-supplied connection (transactional)."""

    async def append_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        contact_id: int,
        event_type: EventType,
        payload: dict[str, Any],
        created_by: int | None,
    ) -> int: ...


@runtime_checkable
class EventBulkWriter(Protocol):
    """Atomic multi-event append (transactional)."""

    async def append_many(
        self,
        events: Sequence[dict[str, Any]],
    ) -> list[int]: ...

    async def complete_and_schedule(
        self,
        *,
        contact_id: int,
        completed_event_type: EventType,
        completed_payload: dict[str, Any],
        scheduled_event_type: EventType,
        scheduled_payload: dict[str, Any],
        created_by: int | None,
    ) -> tuple[int, int]: ...


@runtime_checkable
class EventReader(Protocol):
    async def get_for_contact(self, contact_id: int) -> list[CandidateEvent]: ...

    async def get_for_contact_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
    ) -> list[CandidateEvent]:
        """Same read on the caller's connection — for checks inside a transaction."""
        ...


@runtime_checkable
class EventBulkReader(Protocol):
    async def get_batch_for_contacts(
        self,
        contact_ids: Sequence[int],
    ) -> dict[int, list[CandidateEvent]]: ...

    async def get_counts_by_category(
        self,
        telegram_id: int,
    ) -> dict[FilterCategory, int]: ...


class ReportContactsReader(Protocol):
    async def get_report_contacts(
        self, window_start: date, window_end: date
    ) -> list[ReportContactRow]: ...

    async def get_active_manager_names(self) -> list[str]: ...


@runtime_checkable
class ContactPotentialReader(Protocol):
    """Thin reader over call_bot.contacts restricted to potential queries."""

    async def has_candidates_in_pipeline(self, telegram_id: int) -> bool: ...

    async def get_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        offset: int,
        limit: int,
    ) -> list[ContactRow]: ...

    async def get_filter_counts(
        self,
        telegram_id: int,
    ) -> dict[FilterCategory, int]: ...

    async def count_active(self, telegram_id: int) -> int: ...


@runtime_checkable
class ContactActiveIdsReader(Protocol):
    """Bulk fetch of active (hot/warm) contact ids for a trainee.

    Phase S7: input for `FilterCountsService.compute_counts` — folds events
    in-process for every active contact to count per filter category.
    """

    async def get_active_ids(self, telegram_id: int) -> dict[int, str | None]: ...


@runtime_checkable
class ProgramTypeWriter(Protocol):
    """Upsert contacts.program_type via the call_bot.set_program_type RPC.

    Returns True if the value changed, False if already the same.
    """

    async def set_program_type(
        self,
        contact_id: int,
        program_type: str,
    ) -> bool: ...

    async def get_program_type(self, contact_id: int) -> str | None: ...
