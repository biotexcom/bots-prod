"""Repository protocols — ISP-split by consumer use-case (Contact only)."""

from typing import Any, Protocol, runtime_checkable

from call_bot.models.contact import Contact

__all__ = [
    "ContactBatchReader",
    "ContactBulkDeleter",
    "ContactBulkWriter",
    "ContactByIdReader",
    "ContactPhoneChecker",
]


@runtime_checkable
class ContactBatchReader(Protocol):
    """BatchService — circular batch fetching."""

    async def get_batch_after(self, after_id: int, count: int) -> list[Contact]: ...
    async def count_all(self) -> int: ...
    async def get_id_at_offset(self, offset: int) -> int: ...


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

    async def bulk_insert(self, rows: list[dict[str, Any]]) -> int: ...


@runtime_checkable
class ContactBulkDeleter(Protocol):
    """DevLoadService — delete all contacts."""

    async def delete_all(self) -> None: ...
