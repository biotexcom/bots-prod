"""Migration runner — applies SQL files from db/migrations/call_bot/.

Usage: await run_migrations(pool) at startup before any DB access.
"""

from __future__ import annotations

from pathlib import Path

import asyncpg
import structlog

logger = structlog.get_logger(__name__)

_MIGRATIONS_DIR = Path(__file__).parent / "migrations" / "call_bot"

_CREATE_TRACKING_TABLE = """\
CREATE TABLE IF NOT EXISTS call_bot.applied_migrations (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    filename text NOT NULL UNIQUE,
    applied_at timestamptz NOT NULL DEFAULT now()
);
"""


_LOCK_ID = 77_000_001  # advisory lock ID for migration runner


async def run_migrations(pool: asyncpg.Pool) -> None:
    """Scan migration files and apply unapplied ones in filename order.

    Safe to call from multiple processes — uses pg_advisory_lock to prevent
    race conditions (bot + api start concurrently, both call this).
    Runs each migration in a separate transaction.
    """
    async with pool.acquire() as conn:
        # Exclusive lock — only one process runs migrations at a time.
        await conn.execute("SELECT pg_advisory_lock($1)", _LOCK_ID)
        try:
            # Ensure schema + tracking table exist
            await conn.execute("CREATE SCHEMA IF NOT EXISTS call_bot")
            await conn.execute(_CREATE_TRACKING_TABLE)

            # Get already-applied filenames
            applied_rows = await conn.fetch(
                "SELECT filename FROM call_bot.applied_migrations"
            )
            applied: set[str] = {r["filename"] for r in applied_rows}

            # Scan migration files, sorted by filename
            if not _MIGRATIONS_DIR.exists():
                logger.warning(
                    "migrations_dir_missing", path=str(_MIGRATIONS_DIR),
                )
                return

            sql_files = sorted(
                f
                for f in _MIGRATIONS_DIR.iterdir()
                if f.suffix == ".sql" and f.name not in applied
            )

            if not sql_files:
                logger.info(
                    "migrations_up_to_date", applied_count=len(applied),
                )
                return

            for sql_file in sql_files:
                sql = sql_file.read_text(encoding="utf-8")
                try:
                    async with conn.transaction():
                        await conn.execute(sql)
                        await conn.execute(
                            "INSERT INTO call_bot.applied_migrations "
                            "(filename) VALUES ($1)",
                            sql_file.name,
                        )
                except Exception:
                    logger.exception(
                        "migration_failed", filename=sql_file.name,
                    )
                    raise
                logger.info("migration_applied", filename=sql_file.name)
        finally:
            await conn.execute(
                "SELECT pg_advisory_unlock($1)", _LOCK_ID,
            )

    logger.info(
        "migrations_complete",
        applied_new=len(sql_files),
        total=len(applied) + len(sql_files),
    )
