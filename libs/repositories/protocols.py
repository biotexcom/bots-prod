"""Repository protocols for Manager — ISP-split by consumer use-case."""

from typing import Any, Protocol, runtime_checkable

from libs.models.enums import ManagerRole
from libs.models.manager import Manager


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
class ManagerBulkWriter(Protocol):
    """DevLoadService — upsert managers."""

    async def upsert(self, row: dict[str, Any]) -> None: ...


@runtime_checkable
class ManagerBulkDeleter(Protocol):
    """DevLoadService — delete managers by telegram_id."""

    async def delete_by_telegram_ids(self, telegram_ids: list[int]) -> None: ...


@runtime_checkable
class ManagerSpreadsheetWriter(Protocol):
    """GoogleSheetsClient — save spreadsheet_id after creation."""

    async def update_spreadsheet_id(
        self,
        manager_id: int,
        spreadsheet_id: str,
    ) -> None: ...
