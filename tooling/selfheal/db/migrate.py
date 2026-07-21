"""selfheal migration runner — SEPARATE from the bot's db/migrate.py.

Single namespace, applies tooling/selfheal/db/migrations/*.sql in filename
order; tracking table public.applied_migrations in the selfheal DB itself;
advisory lock serializes concurrent callers (design D19: the bot runner
never learns about selfheal).
"""

from __future__ import annotations

from pathlib import Path

import asyncpg
import structlog

logger = structlog.get_logger(__name__)

_MIGRATIONS_DIR = Path(__file__).parent / "migrations"
_LOCK_ID = 77_000_002  # distinct from db/migrate.py's 77_000_001

_CREATE_TRACKING = """\
CREATE TABLE IF NOT EXISTS applied_migrations (
    filename text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);
"""


async def run_selfheal_migrations(pool: asyncpg.Pool) -> int:
    """Apply unapplied migrations; return how many were applied."""
    applied_count = 0
    async with pool.acquire() as conn:
        await conn.execute("SELECT pg_advisory_lock($1)", _LOCK_ID)
        try:
            await conn.execute(_CREATE_TRACKING)
            rows = await conn.fetch("SELECT filename FROM applied_migrations")
            done = {r["filename"] for r in rows}
            files = sorted(
                f
                for f in _MIGRATIONS_DIR.iterdir()
                if f.suffix == ".sql" and f.name not in done
            )
            for sql_file in files:
                logger.info("selfheal_migrate_started", filename=sql_file.name)
                async with conn.transaction():
                    await conn.execute(sql_file.read_text(encoding="utf-8"))
                    await conn.execute(
                        "INSERT INTO applied_migrations (filename) VALUES ($1)",
                        sql_file.name,
                    )
                logger.info("selfheal_migrate_completed", filename=sql_file.name)
                applied_count += 1
        finally:
            await conn.execute("SELECT pg_advisory_unlock($1)", _LOCK_ID)
    return applied_count
