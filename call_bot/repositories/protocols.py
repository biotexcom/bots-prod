"""Repository protocols — ISP-split by consumer use-case (Contact only)."""

from typing import Any, Protocol, runtime_checkable

from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone

__all__ = [
    "ContactAssignmentFetcher",
    "ContactAssignmentReleaser",
    "ContactBatchReader",
    "ContactBulkDeleter",
    "ContactBulkWriter",
    "ContactByIdReader",
    "ContactCallMarker",
    "ContactCreator",
    "ContactDispositionWriter",
    "ContactFieldUpdater",
    "ContactPhoneBulkWriter",
    "ContactPhoneChecker",
    "ContactPhoneReader",
    "ContactPhoneWriter",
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
    """ImportService — check existing phones before import."""

    async def get_existing_phones(self, phones: list[str]) -> set[str]: ...


@runtime_checkable
class ContactByIdReader(Protocol):
    """Dialog getters — fetch single contact by ID."""

    async def get_by_id(self, contact_id: int) -> Contact: ...


@runtime_checkable
class ContactBulkWriter(Protocol):
    """ImportService — bulk insert new contacts."""

    async def bulk_insert(self, rows: list[dict[str, Any]]) -> list[int]: ...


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
class ContactBulkDeleter(Protocol):
    """DevLoadService — delete all contacts."""

    async def delete_all(self) -> None: ...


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


@runtime_checkable
class ContactPhoneBulkWriter(Protocol):
    """ImportService — bulk insert phones for new contacts."""

    async def bulk_insert_phones(self, rows: list[dict[str, object]]) -> int: ...
