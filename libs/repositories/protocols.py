"""Repository protocols for Manager — ISP-split by consumer use-case."""

from typing import Protocol, runtime_checkable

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
    """Manager list read access (retained for future admin surface)."""

    async def get_all(self) -> list[Manager]: ...
    async def get_by_id(self, manager_id: int) -> Manager | None: ...
