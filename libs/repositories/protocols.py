"""Repository protocols — ISP-split by consumer use-case."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from libs.models.contact import Contact
from libs.models.contact_phone import ContactPhone
from libs.models.enums import ManagerRole
from libs.models.manager import Manager

if TYPE_CHECKING:
    import asyncpg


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


@runtime_checkable
class ContactByIdReader(Protocol):
    """Dialog getters — fetch single contact by ID."""

    async def get_by_id(self, contact_id: int) -> Contact: ...


@runtime_checkable
class ContactPhoneReader(Protocol):
    """Webapp form — read phones for a contact."""

    async def get_by_contact_id(self, contact_id: int) -> list[ContactPhone]: ...


@runtime_checkable
class ContactInProgramWriter(Protocol):
    """FinaleService — atomic event + status='in_program' write."""

    async def mark_in_program_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
    ) -> None: ...


@runtime_checkable
class ContactArchiveWriter(Protocol):
    """ArchiveService — atomic event + status='archived' + move-to-trash write."""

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
    """ReturnToQueueService — reset contact ownership for callback flow."""

    async def return_to_queue_fields_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        status: str,
        available_from: date,
    ) -> None: ...
