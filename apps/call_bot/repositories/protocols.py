"""Repository protocols — ISP-split by consumer use-case (Contact only)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, TypedDict, runtime_checkable

from apps.call_bot.models.archive_history import ArchiveHistory
from apps.call_bot.models.contact import Contact
from apps.call_bot.models.contact_phone import ContactPhone
from apps.call_bot.models.history_entry import HistoryEntry
from apps.call_bot.models.live_card import LiveCardByDigits
from libs.repositories.protocols import (
    ContactArchiveWriter,
    ContactByIdReader,
    ContactInProgramWriter,
    ContactPhoneReader,
    ContactReturnToQueueWriter,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    import asyncpg

__all__ = [
    "ContactAdopter",
    "ContactArchiveHistoryReader",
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
    "ContactPhoneReader",
    "ContactPhoneWriter",
    "ContactPipelineMarker",
    "ContactReturnToQueueWriter",
    "LiveCardByDigitsReader",
    "PhoneGuardGateway",
    "PhoneHistoryReader",
]


@runtime_checkable
class ContactArchiveHistoryReader(Protocol):
    """Trainee card — newest archive record matching a contact's phone(s)."""

    async def get_archive_history_by_contact(
        self, contact_id: int
    ) -> ArchiveHistory | None: ...


@runtime_checkable
class ContactBatchReader(Protocol):
    """BatchService — assign + cursor positioning."""

    async def assign_batch(
        self, telegram_id: int, count: int, after_id: int = 0
    ) -> list[Contact]: ...
    async def assign_priority_batch(
        self, telegram_id: int, count: int, sources: frozenset[str]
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
class LiveCardByDigitsReader(Protocol):
    """The add screen — who, if anybody, already owns this number."""

    async def find_live_cards_by_digits(
        self, digits: Sequence[str]
    ) -> list[LiveCardByDigits]:
        """Live cards owning any of these digit keys, newest card first."""
        ...


@runtime_checkable
class PhoneHistoryReader(Protocol):
    """The add screen — what this number's past says, if anything."""

    async def get_phone_history(self, digits: Sequence[str]) -> list[HistoryEntry]:
        """Admitted past events for these digit keys, oldest first."""
        ...


@runtime_checkable
class PhoneConflictGateway(Protocol):
    """What ANY guarded phone writer needs: the conflict lookup + the write.

    `ContactFormService` (the edit path) uses exactly this slice — it never
    touches the trash or the adopt merge (DI rule 14: inject only the slice).
    """

    async def find_live_cards_by_digits_on_conn(
        self, conn: asyncpg.Connection, digits: Sequence[str]
    ) -> list[LiveCardByDigits]:
        """Live cards owning any of these digit keys, inside the transaction."""
        ...

    async def replace_phones_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        phones: list[PhoneRow],
    ) -> None:
        """Write the merged phone set through the de-duplicating RPC."""
        ...


@runtime_checkable
class PhoneGuardGateway(PhoneConflictGateway, Protocol):
    """The manual-add save's WHOLE data surface — conflict slice + adopt pair."""

    async def find_trashed_by_digits_on_conn(
        self, conn: asyncpg.Connection, digits: Sequence[str]
    ) -> int | None:
        """The newest trashed contact number owning any of these digit keys."""
        ...

    async def get_by_contact_id_on_conn(
        self, conn: asyncpg.Connection, contact_id: int
    ) -> list[ContactPhone]:
        """This card's existing phones — the left half of the adopt merge."""
        ...


@runtime_checkable
class ContactByIdAnyReader(Protocol):
    """History readers — fetch a contact by ID from contacts OR contacts_trash."""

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

    async def apply_disposition_on_conn(
        self,
        conn: asyncpg.Connection,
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

    async def update_fields_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        fields: dict[str, object],
    ) -> None:
        """The in-transaction twin — the edit path writes fields + phones as one."""
        ...


class PhoneRow(TypedDict):
    """The jsonb row shape for `replace_contact_phones`.

    Producers: `contact_form_service._phone_to_dict` (form create/edit) and
    `adopt._to_row` (the merge); the RPC reads the keys in SQL.
    """

    phone: str
    country_code: str
    is_primary: bool
    has_telegram: bool
    telegram_username: str | None
    has_whatsapp: bool


@runtime_checkable
class ContactPhoneWriter(Protocol):
    """Webapp form — replace all phones for a contact (atomic)."""

    async def replace_phones(
        self, contact_id: int, phones: list[PhoneRow]
    ) -> list[ContactPhone]: ...

    async def replace_phones_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        phones: list[PhoneRow],
    ) -> None: ...


@runtime_checkable
class ContactCreator(Protocol):
    """Webapp — create a new contact inside a transaction."""

    async def create_contact_on_conn(  # noqa: PLR0913
        self,
        conn: asyncpg.Connection,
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
        has_uz_phone: bool,
    ) -> int: ...


@runtime_checkable
class ContactAdopter(ContactCreator, Protocol):
    """Everything the manual-add save writes to `contacts`, in ONE transaction.

    Extends `ContactCreator` rather than re-declaring its INSERT: the save is
    adopt-OR-insert, so one dependency covers both arms and the service stays
    inside the argument cap.
    """

    async def get_for_update_on_conn(
        self, conn: asyncpg.Connection, contact_id: int
    ) -> Contact | None:
        """Lock one live card for the rest of the transaction."""
        ...

    async def update_fields_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        fields: dict[str, object],
    ) -> None:
        """Write the merged form fields onto the locked card."""
        ...

    async def mark_adopted_on_conn(
        self, conn: asyncpg.Connection, contact_id: int, telegram_id: int
    ) -> None:
        """Hand the card to its new owner (status, disposition, call leftovers)."""
        ...


@runtime_checkable
class ContactPipelineMarker(Protocol):
    """PipelineEntryService — stamp pipeline_added_at inside a transaction."""

    async def set_pipeline_added_at_on_conn(
        self, conn: asyncpg.Connection, contact_id: int
    ) -> None: ...
