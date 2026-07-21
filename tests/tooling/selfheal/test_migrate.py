from __future__ import annotations

import asyncpg
import pytest

from tooling.selfheal.db.migrate import run_selfheal_migrations

_TABLES = (
    "artifacts",
    "repairs",
    "package_updates",
    "metrics",
    "runs",
    "state",
)


async def test_fresh_migrate_creates_six_tables(
    selfheal_pool: asyncpg.Pool,
) -> None:
    applied = await run_selfheal_migrations(selfheal_pool)
    assert applied == 1
    for table in _TABLES:
        exists = await selfheal_pool.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = $1)",
            table,
        )
        assert exists is True, f"{table} missing"


async def test_migrate_is_idempotent(selfheal_pool: asyncpg.Pool) -> None:
    assert await run_selfheal_migrations(selfheal_pool) == 1
    assert await run_selfheal_migrations(selfheal_pool) == 0


async def test_repairs_status_check_rejects_unknown(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)

    with pytest.raises(asyncpg.CheckViolationError):
        await selfheal_pool.execute(
            "INSERT INTO repairs (found_by, status) VALUES ($1, $2)",
            "checker",
            "bogus",
        )
