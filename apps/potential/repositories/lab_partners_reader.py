"""LabPartnersReader — potential-owned THIN reader of call_bot.lab_partners
(1c C16/Task 9 decision): potential never imports the lab project, so the producer's
STATE `LABS:` block and the `send_to_lab` seatbelt read the shared table via
this reader (same shared-schema pattern as `managers`; DDL owner = the
call_bot migration)."""

from __future__ import annotations

from dataclasses import dataclass

import asyncpg


@dataclass(frozen=True, slots=True)
class LabRow:
    id: int
    name: str
    address: str | None
    # 1d C18: the LABS block tells the brain the translation target.
    language: str = "uz"


class LabPartnersReader:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def active_labs(self) -> list[LabRow]:
        rows = await self._pool.fetch(
            """
            SELECT id, name, address, language FROM call_bot.lab_partners
            WHERE is_active
            ORDER BY id
            """
        )
        return [
            LabRow(
                id=r["id"],
                name=r["name"],
                address=r["address"],
                language=r["language"],
            )
            for r in rows
        ]
