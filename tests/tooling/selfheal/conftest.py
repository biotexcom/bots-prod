"""Throwaway selfheal test DB per test on the :5433 container.

Mirror of tests/libs/test_migrate_fresh_db.py:31-63 — a separate DATABASE is
the only clean isolation (never bots_test; never the native PG — D19).
"""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio

_FRESH_DB = f"selfheal_test_{os.environ.get('PYTEST_XDIST_WORKER', 'main')}"


async def _init_conn(conn: asyncpg.Connection) -> None:
    # 3-line twin of libs/providers/infra.py::_init_connection — private
    # symbol there; below the dry extraction floor here.
    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog"
    )


@pytest_asyncio.fixture
async def selfheal_pool() -> AsyncIterator[asyncpg.Pool]:
    dsn = os.environ.get("DATABASE_TEST_ADMIN_URL")
    if not dsn:
        pytest.skip("DATABASE_TEST_ADMIN_URL not set")
    admin = await asyncpg.connect(dsn=dsn)
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{_FRESH_DB}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{_FRESH_DB}"')
    finally:
        await admin.close()
    pool = await asyncpg.create_pool(
        dsn=dsn,
        database=_FRESH_DB,
        min_size=1,
        max_size=2,
        command_timeout=30,
        init=_init_conn,
    )
    assert pool is not None
    try:
        yield pool
    finally:
        await pool.close()
        admin = await asyncpg.connect(dsn=dsn)
        try:
            await admin.execute(f'DROP DATABASE IF EXISTS "{_FRESH_DB}" WITH (FORCE)')
        finally:
            await admin.close()
