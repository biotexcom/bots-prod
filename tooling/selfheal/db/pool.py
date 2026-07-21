"""Connection pool for the LIVE selfheal database (design D19).

Own DSN, own database — never the bot's pool, never `bots_dev`. Tests never
call this: they build throwaway pools on the :5433 container instead.
"""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import asyncpg

DEFAULT_DSN = "postgresql:///selfheal"


async def _init_conn(conn: asyncpg.Connection) -> None:
    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog"
    )


@asynccontextmanager
async def open_selfheal_pool() -> AsyncIterator[asyncpg.Pool]:
    """Yield a pool for `SELFHEAL_DATABASE_URL` (default: local socket DSN)."""
    dsn = os.environ.get("SELFHEAL_DATABASE_URL", DEFAULT_DSN)
    pool = await asyncpg.create_pool(
        dsn=dsn, min_size=1, max_size=4, command_timeout=60, init=_init_conn
    )
    if pool is None:  # pragma: no cover — asyncpg only returns None on misuse
        raise RuntimeError(f"could not open a selfheal pool for {dsn}")
    try:
        yield pool
    finally:
        await pool.close()
