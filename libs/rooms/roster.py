"""`RoomRoster` — the ONE allowed set of a room, across four professions (C3, C18).

A room holds lab operators, managers, doctors and nurses at once. Each profession
lives in its own table, and `apps/lab` may not import `apps/doctor` — so the union
lives here, in `libs/`, and both surfaces consume it.

ONE query with `UNION ALL`, never four round-trips: a membership check runs on
every single update that reaches a room.
"""

from __future__ import annotations

from dataclasses import dataclass

import asyncpg

from libs.models.enums import SpeakerRole

# Ordered so the FIRST row wins when one person appears twice (a doctor who is
# also a manager reads as a doctor — the more specific clinical role).
_ROSTER_SQL = """
    SELECT o.telegram_id, 'lab_operator' AS role, 1 AS rank
    FROM call_bot.lab_partner_operators o
    WHERE o.lab_id = $1 AND o.telegram_id = $2
    UNION ALL
    SELECT d.telegram_id,
           CASE WHEN d.medical_role = 'chief_doctor' THEN 'chief_doctor'
                ELSE 'doctor' END AS role,
           2 AS rank
    FROM call_bot.doctor_partners d
    WHERE d.is_active AND d.telegram_id = $2
    UNION ALL
    SELECT n.telegram_id, 'nurse' AS role, 3 AS rank
    FROM call_bot.nurses n
    WHERE n.is_active AND n.telegram_id = $2
    UNION ALL
    SELECT m.telegram_id,
           CASE WHEN m.role = 'owner' THEN 'owner' ELSE 'manager' END AS role,
           4 AS rank
    FROM call_bot.managers m
    WHERE m.is_active AND m.role IN ('manager', 'trainee', 'owner')
      AND m.telegram_id = $2
    ORDER BY rank
    LIMIT 1
"""

_MEMBERS_SQL = """
    SELECT o.telegram_id, 'lab_operator' AS role
    FROM call_bot.lab_partner_operators o
    WHERE o.lab_id = $1
    UNION ALL
    SELECT d.telegram_id,
           CASE WHEN d.medical_role = 'chief_doctor' THEN 'chief_doctor'
                ELSE 'doctor' END AS role
    FROM call_bot.doctor_partners d
    WHERE d.is_active
    UNION ALL
    SELECT n.telegram_id, 'nurse' AS role
    FROM call_bot.nurses n
    WHERE n.is_active
    UNION ALL
    SELECT m.telegram_id,
           CASE WHEN m.role = 'owner' THEN 'owner' ELSE 'manager' END AS role
    FROM call_bot.managers m
    WHERE m.is_active AND m.role IN ('manager', 'trainee', 'owner')
"""


@dataclass(frozen=True, slots=True)
class RosterMember:
    """One person who belongs in a lab's rooms."""

    telegram_id: int
    role: SpeakerRole


class RoomRoster:
    """Who may be in a lab's rooms, and as what."""

    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def role_of(self, lab_id: int, telegram_id: int) -> SpeakerRole | None:
        """This person's role in this lab's rooms, or None if they do not belong.

        Resolved at WRITE time by every caller that stores it, so a later role
        change never rewrites what somebody WAS when they spoke (C18).
        """
        row = await self._pool.fetchrow(_ROSTER_SQL, lab_id, telegram_id)
        return SpeakerRole(row["role"]) if row is not None else None

    async def is_allowed(self, lab_id: int, telegram_id: int) -> bool:
        """Membership, in one query — this runs on every update into a room."""
        return await self.role_of(lab_id, telegram_id) is not None

    async def members(self, lab_id: int) -> list[RosterMember]:
        """Everyone who belongs, for `sync_group_members` to compare against."""
        rows = await self._pool.fetch(_MEMBERS_SQL, lab_id)
        seen: dict[int, SpeakerRole] = {}
        for row in rows:
            # First writer wins, and the UNION order is clinical-role first.
            seen.setdefault(int(row["telegram_id"]), SpeakerRole(row["role"]))
        return [
            RosterMember(telegram_id=tid, role=role)
            for tid, role in sorted(seen.items())
        ]
