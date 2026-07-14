"""DoctorRegistryRepository — the doctor registry snapshot + nurse membership.

Reads the `doctor_groups` / `doctor_partners` / `doctor_duties` tables into an
immutable `DoctorRegistry` (loaded once at boot) and answers the guard's
"is this telegram_id a nurse of that group?" question live per callback.
"""

from __future__ import annotations

import asyncpg

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel


class DoctorRegistryRepository:
    """Pool-only reader for the doctor registry tables."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def load(self) -> DoctorRegistry:
        """Snapshot every active group + active-doctor duty into a DoctorRegistry."""
        group_rows = await self._pool.fetch(
            "SELECT id, tg_group_id, label FROM call_bot.doctor_groups "
            "WHERE is_active ORDER BY id"
        )
        groups = tuple(
            DoctorGroupConfig(
                group_db_id=r["id"],
                tg_group_id=r["tg_group_id"],
                label=DoctorGroupLabel(r["label"]),
            )
            for r in group_rows
        )
        duty_rows = await self._pool.fetch(
            """
            SELECT d.id AS duty_id, d.doctor_id, p.telegram_id, p.full_name,
                   d.duty, d.group_id, g.tg_group_id, d.is_primary
            FROM call_bot.doctor_duties d
            JOIN call_bot.doctor_partners p ON p.id = d.doctor_id
            JOIN call_bot.doctor_groups g ON g.id = d.group_id
            WHERE d.is_active AND p.is_active AND g.is_active
            ORDER BY d.id
            """
        )
        duties = tuple(
            DutyRow(
                duty_id=r["duty_id"],
                doctor_id=r["doctor_id"],
                doctor_telegram_id=r["telegram_id"],
                doctor_full_name=r["full_name"],
                duty=DoctorDutyKind(r["duty"]),
                group_db_id=r["group_id"],
                tg_group_id=r["tg_group_id"],
                is_primary=r["is_primary"],
            )
            for r in duty_rows
        )
        return DoctorRegistry(groups=groups, duties=duties)

    async def nurse_name(
        self, *, group_db_id: int, telegram_id: int
    ) -> str | None:
        """The active nurse's full name for speaker attribution (ф5 §4.18-A1);
        None = this telegram_id is not a nurse of the group."""
        name: str | None = await self._pool.fetchval(
            """
            SELECT n.full_name
            FROM call_bot.nurses n
            JOIN call_bot.doctor_nurse dn ON dn.nurse_id = n.id
            JOIN call_bot.doctor_duties d ON d.doctor_id = dn.doctor_id
            WHERE d.group_id = $1 AND d.is_active
              AND n.is_active AND n.telegram_id = $2
            LIMIT 1
            """,
            group_db_id,
            telegram_id,
        )
        return name

    async def nurse_id_of_group(
        self, *, group_db_id: int, telegram_id: int
    ) -> int | None:
        """The `nurses.id` of an active nurse of this group, or None (ф5 rights:
        a recorded verdict is attributed to a row id, never to a telegram id)."""
        nurse_id: int | None = await self._pool.fetchval(
            """
            SELECT n.id
            FROM call_bot.nurses n
            JOIN call_bot.doctor_nurse dn ON dn.nurse_id = n.id
            JOIN call_bot.doctor_duties d ON d.doctor_id = dn.doctor_id
            WHERE d.group_id = $1 AND d.is_active
              AND n.is_active AND n.telegram_id = $2
            LIMIT 1
            """,
            group_db_id,
            telegram_id,
        )
        return nurse_id

    async def is_nurse_of_group(self, *, group_db_id: int, telegram_id: int) -> bool:
        """True if `telegram_id` is an active nurse of a doctor serving this group."""
        return bool(
            await self._pool.fetchval(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM call_bot.nurses n
                    JOIN call_bot.doctor_nurse dn ON dn.nurse_id = n.id
                    JOIN call_bot.doctor_duties d ON d.doctor_id = dn.doctor_id
                    WHERE d.group_id = $1 AND d.is_active
                      AND n.is_active AND n.telegram_id = $2
                )
                """,
                group_db_id,
                telegram_id,
            )
        )
