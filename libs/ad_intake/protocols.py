"""Repository Protocol — defined where it is consumed (the service layer)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import asyncpg

from libs.ad_intake.models import AdDedupMatch, ManagerSeat


@runtime_checkable
class AdIntakeRepo(Protocol):
    async def find_live_contact_by_phone_on_conn(
        self, conn: asyncpg.Connection, phone: str
    ) -> AdDedupMatch | None: ...

    async def find_trashed_contact_by_phone_on_conn(
        self, conn: asyncpg.Connection, phone: str
    ) -> int | None: ...

    async def get_ad_receiver_seats_on_conn(
        self, conn: asyncpg.Connection, *, pool_flag_column: str, recency_source: str
    ) -> list[ManagerSeat]: ...

    async def get_active_seats_on_conn(
        self, conn: asyncpg.Connection, *, recency_source: str
    ) -> list[ManagerSeat]: ...

    async def create_ad_contact_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        name: str | None,
        age: int | None,
        source: str,
        assigned_to: int | None,
        has_uz_phone: bool,
    ) -> int: ...

    async def replace_primary_phone_on_conn(
        self, conn: asyncpg.Connection, contact_id: int, *, phone: str
    ) -> None: ...

    async def refresh_ad_contact_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        source: str,
        assigned_to: int | None,
    ) -> None: ...

    async def set_source_on_conn(
        self, conn: asyncpg.Connection, contact_id: int, *, source: str
    ) -> None: ...

    def acquire(self) -> asyncpg.pool.PoolAcquireContext: ...

    async def lock_ad_assignment_on_conn(self, conn: asyncpg.Connection) -> None: ...
