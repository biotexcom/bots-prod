"""Repository protocols — ISP-split by consumer use-case."""

from typing import Any, Protocol, runtime_checkable

from call_bot.models.contact import Contact
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager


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
class ManagerAuthChecker(Protocol):
    """Access middleware — check if user is registered manager."""

    async def get_by_telegram_id(self, telegram_id: int) -> Manager | None: ...


@runtime_checkable
class ManagerRoleReader(Protocol):
    """BatchService — get active managers for position calc."""

    async def get_active_by_role(self, role: ManagerRole) -> list[Manager]: ...


@runtime_checkable
class ManagerListReader(Protocol):
    """Manager management — list + detail views."""

    async def get_all(self) -> list[Manager]: ...
    async def get_by_id(self, manager_id: int) -> Manager | None: ...


@runtime_checkable
class ManagerActiveWriter(Protocol):
    """Manager management — activate/deactivate."""

    async def update_active(self, manager_id: int, *, is_active: bool) -> Manager: ...


@runtime_checkable
class ContactBulkDeleter(Protocol):
    """DevLoadService — delete all contacts."""

    async def delete_all(self) -> None: ...


@runtime_checkable
class ManagerBulkWriter(Protocol):
    """DevLoadService — upsert managers."""

    async def upsert(self, row: dict[str, Any]) -> None: ...


@runtime_checkable
class ManagerBulkDeleter(Protocol):
    """DevLoadService — delete managers by telegram_id."""

    async def delete_by_telegram_ids(self, telegram_ids: list[int]) -> None: ...
