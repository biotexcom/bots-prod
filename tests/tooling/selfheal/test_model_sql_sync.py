"""Drift-lock: every model.py StrEnum mirrors its SQL CHECK list 1:1.

model.py's own contract says "a NEW member = enum member + a new migration
widening the CHECK" — a two-file edit that drifts silently without this pin.

The comparison reads the EFFECTIVE constraint from `pg_constraint` after every
migration has run, not the text of one migration file: from f5a on, the status
CHECK is dropped and re-added across files, so a regex over `001_init.sql`
would pin a set that no longer exists (plan C5).
"""

from __future__ import annotations

import re
from enum import StrEnum

import asyncpg
import pytest

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.model import (
    CloseLabel,
    FoundBy,
    Importance,
    Kind,
    Provenance,
    RepairStatus,
    RotSpeed,
    World,
)


async def _check_values(pool: asyncpg.Pool, table: str, column: str) -> set[str]:
    """The EFFECTIVE CHECK list after every migration — the real contract."""
    definition: str | None = await pool.fetchval(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conrelid = $1::regclass AND contype = 'c' "
        "AND pg_get_constraintdef(oid) LIKE '%' || $2 || ' = ANY%'",
        table,
        column,
    )
    assert definition is not None, f"no CHECK list for {table}.{column}"
    # Read ONLY the ARRAY this column is compared against. A constraint may
    # also carry a guard clause naming other literals — chk_closed_reasoned
    # opens with `status <> 'closed' OR ...` — and a whole-definition scrape
    # would swallow those as if they were members of this enum.
    array = re.search(rf"{column} = ANY \(ARRAY\[(.*?)\]\)", definition, re.DOTALL)
    assert array is not None, f"no `{column} = ANY (ARRAY[...])` in: {definition}"
    return set(re.findall(r"'([a-z_]+)'", array.group(1)))


@pytest.mark.parametrize(
    ("enum_type", "table", "column"),
    [
        (World, "artifacts", "world"),
        (Kind, "artifacts", "kind"),
        (RotSpeed, "artifacts", "rot_speed"),
        (Importance, "artifacts", "importance"),
        (FoundBy, "repairs", "found_by"),
        (Provenance, "repairs", "provenance"),
        (RepairStatus, "repairs", "status"),
        (CloseLabel, "repairs", "close_label"),
    ],
)
async def test_enum_matches_sql_check(
    selfheal_pool: asyncpg.Pool,
    enum_type: type[StrEnum],
    table: str,
    column: str,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    assert {member.value for member in enum_type} == await _check_values(
        selfheal_pool, table, column
    )
