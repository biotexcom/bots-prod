"""Migration 002 — third program_type 'donor' in the CHECK + the RPC (B1).

The 002 SQL is executed directly (the same convention as
``test_data_migration.py`` for 001): a sibling test re-runs 001_init.sql against
the shared test DB, which reverts ``set_program_type`` to its pre-donor form, and
``run_migrations`` is idempotent (it skips an already-recorded 002). Applying the
file directly makes this test order-independent while still verifying the exact
shipped SQL.
"""

from __future__ import annotations

from pathlib import Path

import asyncpg
import pytest

from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

_MIGRATION_002 = (
    Path(__file__).resolve().parents[3]
    / "db"
    / "migrations"
    / "potential"
    / "002_program_type_donor.sql"
)


async def _apply_002(pool: asyncpg.Pool) -> None:
    await run_migrations(pool)
    # Re-assert the donor-aware function regardless of any sibling test that
    # re-ran 001_init.sql against the shared DB (see module docstring).
    await pool.execute(_MIGRATION_002.read_text(encoding="utf-8"))


async def _make_contact(pool: asyncpg.Pool) -> int:
    contact_id: int = await pool.fetchval(
        """INSERT INTO call_bot.contacts (name, status, assigned_to)
           VALUES ('Donor Test', 'called', 777) RETURNING id"""
    )
    return contact_id


async def test_donor_value_accepted(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    await _apply_002(test_pool)
    cid = await _make_contact(test_pool)

    ok = await test_pool.fetchval(
        "SELECT call_bot.set_program_type($1, 'donor')", cid
    )
    assert ok is True
    value = await test_pool.fetchval(
        "SELECT program_type FROM call_bot.contacts WHERE id = $1", cid
    )
    assert value == "donor"


async def test_invalid_value_still_rejected(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    await _apply_002(test_pool)
    cid = await _make_contact(test_pool)

    # RAISE ... USING ERRCODE='check_violation' (23514) → CheckViolationError.
    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        await test_pool.fetchval("SELECT call_bot.set_program_type($1, 'bogus')", cid)


async def test_b7_overwrite_any_direction(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # P2: the RPC is an upsert — any direction, latest choice wins.
    await _apply_002(test_pool)
    cid = await _make_contact(test_pool)

    for value in ("donor", "surrogate", "donor"):
        ok = await test_pool.fetchval(
            "SELECT call_bot.set_program_type($1, $2)", cid, value
        )
        assert ok is True
        current = await test_pool.fetchval(
            "SELECT program_type FROM call_bot.contacts WHERE id = $1", cid
        )
        assert current == value
