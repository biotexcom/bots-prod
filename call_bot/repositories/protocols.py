"""Repository protocols — ISP-split by consumer use-case (Contact only)."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone

if TYPE_CHECKING:
    import asyncpg

__all__ = [
    "ContactArchiveWriter",
    "ContactAssignmentFetcher",
    "ContactAssignmentReleaser",
    "ContactBatchReader",
    "ContactByIdAnyReader",
    "ContactByIdReader",
    "ContactCallMarker",
    "ContactCreator",
    "ContactDispositionWriter",
    "ContactFieldUpdater",
    "ContactInProgramWriter",
    "ContactPhoneChecker",
    "ContactPhoneReader",
    "ContactPhoneWriter",
    "ContactReturnToQueueWriter",
]


@runtime_checkable
class ContactBatchReader(Protocol):
    """BatchService — assign + cursor positioning."""

    async def assign_batch(
        self, telegram_id: int, count: int, after_id: int = 0
    ) -> list[Contact]: ...
    async def count_all(self) -> int: ...
    async def get_id_at_offset(self, offset: int) -> int: ...


@runtime_checkable
class ContactCallMarker(Protocol):
    """Webhook/card/refresh — mark contact as called."""

    async def mark_called(
        self, contact_id: int, last_call_status: str, *, cause: int | None = None
    ) -> None: ...
    async def mark_called_batch(
        self, updates: list[tuple[int, str, int | None]]
    ) -> None: ...


@runtime_checkable
class ContactAssignmentFetcher(Protocol):
    """BatchService — get assigned contact IDs/objects for reconciliation."""

    async def get_assigned_ids(self, telegram_id: int) -> list[int]: ...
    async def get_assigned_contacts(self, telegram_id: int) -> list[Contact]: ...


@runtime_checkable
class ContactAssignmentReleaser(Protocol):
    """BatchService — release assigned contacts back to pool."""

    async def release_assigned(self, telegram_id: int) -> int: ...


@runtime_checkable
class ContactPhoneChecker(Protocol):
    """Phone duplicate check (retained after ImportService removal for future import surfaces)."""

    async def get_existing_phones(self, phones: list[str]) -> set[str]: ...


@runtime_checkable
class ContactByIdReader(Protocol):
    """Dialog getters — fetch single contact by ID."""

    async def get_by_id(self, contact_id: int) -> Contact: ...


@runtime_checkable
class ContactByIdAnyReader(Protocol):
    """History readers — fetch a contact by ID from contacts OR contacts_trash.

    Phase S6 Phase 0: contact ids are preserved when moved to trash, so
    history-style consumers (events log, archived/in-program/not-joined cards)
    can resolve a contact regardless of whether it was finalized.
    Returns None when the id exists in neither table.
    """

    async def get_by_id_any(self, contact_id: int) -> Contact | None: ...


@runtime_checkable
class ContactDispositionWriter(Protocol):
    """DispositionService — set disposition + move to trash."""

    async def apply_disposition(
        self,
        contact_id: int,
        *,
        status: str,
        disposition: str,
        disposition_by: int,
        increment_streak: bool = False,
        reset_streak: bool = False,
    ) -> int: ...

    async def move_to_trash(
        self,
        contact_id: int,
        *,
        trash_reason: str,
        trashed_by: int,
    ) -> None: ...


@runtime_checkable
class ContactFieldUpdater(Protocol):
    """Webapp form — update basic contact fields."""

    async def update_fields(
        self, contact_id: int, fields: dict[str, object]
    ) -> None: ...


@runtime_checkable
class ContactPhoneReader(Protocol):
    """Webapp form — read phones for a contact."""

    async def get_by_contact_id(self, contact_id: int) -> list[ContactPhone]: ...


@runtime_checkable
class ContactPhoneWriter(Protocol):
    """Webapp form — replace all phones for a contact (atomic)."""

    async def replace_phones(
        self, contact_id: int, phones: list[dict[str, object]]
    ) -> list[ContactPhone]: ...


@runtime_checkable
class ContactInProgramWriter(Protocol):
    """FinaleService — atomic event + status='in_program' write.

    Phase S6 Phase 6: sets `contacts.status='in_program'` and
    `contacts.in_program_at=now()` inside an open `asyncpg.Connection`
    transaction so the write is atomic with the matching
    `contact_joined_program` event.
    """

    async def mark_in_program_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
    ) -> None: ...


@runtime_checkable
class ContactArchiveWriter(Protocol):
    """ArchiveService — atomic event + status='archived' + move-to-trash write.

    Phase S6 Phase 8: combines two transactional helpers — `mark_archived_on_conn`
    flips `contacts.status='archived'` + `archived_at=now()`, then
    `move_to_trash_on_conn` invokes the `move_to_trash` RPC that copies the row
    to `contacts_trash` (preserving id per migration 005, no CASCADE on
    `candidate_events.contact_id`) and DELETEs from `contacts`. Both run on the
    same caller-supplied `asyncpg.Connection` so the candidate-history event
    INSERT and the trash-table copy commit together.
    """

    async def mark_archived_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
    ) -> None: ...

    async def move_to_trash_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        reason: str,
        by: int,
    ) -> None: ...


@runtime_checkable
class ContactReturnToQueueWriter(Protocol):
    """ReturnToQueueService — reset contact ownership for callback flow.

    Phase S6 Phase 9: clears `assigned_to`, `assigned_at`, sets `status` to the
    HOT/WARM value resolved from the LAST `added_to_pipeline` event, and pushes
    `available_from` to today + 30d so the obzvon queue picks her up after the
    cool-down. Runs INSIDE an open `asyncpg.Connection` transaction so the
    write is atomic with the matching `contact_returned_to_queue` event.
    """

    async def return_to_queue_fields_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        status: str,
        available_from: date,
    ) -> None: ...


@runtime_checkable
class ContactCreator(Protocol):
    """Webapp — create a new contact assigned to the trainee."""

    async def create_contact(
        self,
        *,
        name: str,
        telegram_id: int,
        city: str | None = None,
        age: int | None = None,
        height: int | None = None,
        weight: int | None = None,
        children_count: int | None = None,
        cesarean_count: int | None = None,
        blood_type: str | None = None,
    ) -> int: ...
