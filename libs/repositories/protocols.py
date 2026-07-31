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
class AdPoolSourcesReader(Protocol):
    """BatchService — which ad sources this manager's pool flags cover (AD4).

    Empty frozenset ⇒ not a pool manager (or inactive/unknown) ⇒ the priority
    batch step is skipped entirely for her.
    """

    async def get_ad_pool_sources(self, telegram_id: int) -> frozenset[str]: ...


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

    async def lock_contact_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
    ) -> None:
        """Row-lock the contact so the dedup guard's check-then-write is atomic."""
        ...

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

    async def lock_contact_on_conn(
        self, conn: asyncpg.Connection, contact_id: int
    ) -> None:
        """Row-lock the contact so check-then-write cannot be interleaved."""
        ...

    async def return_to_queue_fields_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        status: str,
        available_from: date,
    ) -> None: ...


@runtime_checkable
class PipelineEntryWriter(Protocol):
    """call_bot pipeline entry — write the potential-domain
    `added_to_pipeline` event on a caller-supplied connection.

    Hides EventType + payload shape + previous-return lookup inside the
    potential implementation. call_bot passes only primitives, so it never
    references a potential symbol (monorepo boundary).
    """

    async def add_to_pipeline_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        contact_id: int,
        disposition: str,
        created_by: int,
    ) -> int: ...


@runtime_checkable
class ObzvonGateReader(Protocol):
    """Obzvon discipline gate — implemented in potential/, consumed by call_bot.

    is_obzvon_locked reads the Redis-cached flag (O(1), no fold) for the render
    path. recompute folds the trainee's potential roster, refreshes the cache,
    and returns the new flag (used by obzvon-entry/pipeline-entry/nightly).
    """

    async def is_obzvon_locked(self, telegram_id: int) -> bool: ...

    async def recompute(self, telegram_id: int) -> bool: ...
