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
    assert applied == 2
    for table in _TABLES:
        exists = await selfheal_pool.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = $1)",
            table,
        )
        assert exists is True, f"{table} missing"


async def test_migrate_is_idempotent(selfheal_pool: asyncpg.Pool) -> None:
    assert await run_selfheal_migrations(selfheal_pool) == 2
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


async def test_closed_status_is_accepted_after_002(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    rid = await selfheal_pool.fetchval(
        "INSERT INTO repairs (found_by, status) VALUES ('checker', 'closed') "
        "RETURNING id"
    )
    assert rid is not None


async def test_002_adds_the_three_lifecycle_columns(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    columns = {
        row["column_name"]
        for row in await selfheal_pool.fetch(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'repairs'"
        )
    }
    assert {"result_summary", "close_label", "close_reason"} <= columns
