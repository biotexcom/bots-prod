"""LabPartnersRepository — the DB-backed lab registry (mig call_bot/019,
1c §4.9). Registry rows replace the `.env` LAB__ identity block; operator
whitelisting replaces the retired `laboratory` manager role."""

from __future__ import annotations

from dataclasses import dataclass

import asyncpg


@dataclass(frozen=True, slots=True)
class LabPartner:
    id: int
    name: str
    address: str | None
    language: str
    group_id: int
    board_topic_id: int
    panel: str
    is_active: bool


class LabPartnersRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def active(self) -> list[LabPartner]:
        rows = await self._pool.fetch(
            """
            SELECT id, name, address, language, group_id, board_topic_id,
                   panel, is_active
            FROM call_bot.lab_partners
            WHERE is_active
            ORDER BY id
            """
        )
        return [LabPartner(**dict(r)) for r in rows]

    async def is_operator(self, telegram_id: int, lab_id: int) -> bool:
        exists: bool = await self._pool.fetchval(
            """
            SELECT EXISTS (
                SELECT 1 FROM call_bot.lab_partner_operators
                WHERE lab_id = $1 AND telegram_id = $2
            )
            """,
            lab_id,
            telegram_id,
        )
        return exists
