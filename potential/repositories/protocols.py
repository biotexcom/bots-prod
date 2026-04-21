"""ISP protocols for potential repos. Handlers depend on protocols, not classes."""

from collections.abc import Sequence
from typing import Any, Protocol, runtime_checkable

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, FilterCategory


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


@runtime_checkable
class ContactPotentialReader(Protocol):
    """Thin reader over call_bot.contacts restricted to potential queries."""

    async def has_candidates_in_pipeline(self, telegram_id: int) -> bool: ...
