"""Namespaced migration runner — applies each namespace's SQL files in filename order.

Namespaces scan `db/migrations/{namespace}/*.sql`. Tracking table
`call_bot.applied_migrations` records `(namespace, filename)` — composite PK
set by migration `003_applied_migrations_namespace.sql`.

Safe to call from multiple processes — uses `pg_advisory_lock` to serialize.
"""

from __future__ import annotations

from pathlib import Path

import asyncpg
import structlog

logger = structlog.get_logger(__name__)

_ROOT = Path(__file__).parent / "migrations"

MIGRATION_NAMESPACES: dict[str, Path] = {
    "call_bot": _ROOT / "call_bot",
    "potential": _ROOT / "potential",
    "lab": _ROOT / "lab",
    # After call_bot: files.contact_id FKs call_bot.contacts (must exist first).
    "conduit": _ROOT / "conduit",
    # After call_bot (023 doctor_partners) + conduit: doctor_cases FKs contacts +
    # doctor_partners.
    "doctor": _ROOT / "doctor",
}

_CREATE_TRACKING_TABLE = """\
CREATE TABLE IF NOT EXISTS call_bot.applied_migrations (
    id integer GENERATED ALWAYS AS IDENTITY,
    filename text NOT NULL UNIQUE,
    applied_at timestamptz NOT NULL DEFAULT now()
);
"""

_LOCK_ID = 77_000_001


async def run_migrations(pool: asyncpg.Pool) -> None:
    """Apply every unapplied migration across every namespace."""
    async with pool.acquire() as conn:
        await conn.execute("SELECT pg_advisory_lock($1)", _LOCK_ID)
        try:
            await conn.execute("CREATE SCHEMA IF NOT EXISTS call_bot")
            await conn.execute(_CREATE_TRACKING_TABLE)

            # Detect whether namespace column exists yet (pre-migration-003 state).
            has_namespace = await conn.fetchval(
                """
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'call_bot'
                      AND table_name = 'applied_migrations'
                      AND column_name = 'namespace'
                )
                """
            )

            if has_namespace:
                applied_rows = await conn.fetch(
                    "SELECT namespace, filename FROM call_bot.applied_migrations"
                )
                applied: set[tuple[str, str]] = {
                    (r["namespace"], r["filename"]) for r in applied_rows
                }
            else:
                # Legacy state — no namespace column. All prior rows = call_bot.
                applied_rows = await conn.fetch(
                    "SELECT filename FROM call_bot.applied_migrations"
                )
                applied = {("call_bot", r["filename"]) for r in applied_rows}

            new_count = 0
            for namespace, directory in MIGRATION_NAMESPACES.items():
                if not directory.exists():
                    logger.warning(
                        "migrations_dir_missing",
                        namespace=namespace,
                        path=str(directory),
                    )
                    continue

                files = sorted(
                    f
                    for f in directory.iterdir()
                    if f.suffix == ".sql" and (namespace, f.name) not in applied
                )
                for sql_file in files:
                    sql = sql_file.read_text(encoding="utf-8")
                    try:
                        async with conn.transaction():
                            await conn.execute(sql)
                            # Re-check namespace column after each migration — the
                            # 003 migration itself adds the column mid-loop.
                            has_namespace_now = await conn.fetchval(
                                """
                                SELECT EXISTS (
                                    SELECT 1 FROM information_schema.columns
                                    WHERE table_schema = 'call_bot'
                                      AND table_name = 'applied_migrations'
                                      AND column_name = 'namespace'
                                )
                                """
                            )
                            if has_namespace_now:
                                await conn.execute(
                                    "INSERT INTO call_bot.applied_migrations "
                                    "(namespace, filename) VALUES ($1, $2)",
                                    namespace,
                                    sql_file.name,
                                )
                            else:
                                await conn.execute(
                                    "INSERT INTO call_bot.applied_migrations "
                                    "(filename) VALUES ($1)",
                                    sql_file.name,
                                )
                    except Exception:
                        logger.exception(
                            "migration_failed",
                            namespace=namespace,
                            filename=sql_file.name,
                        )
                        raise
                    logger.info(
                        "migration_applied",
                        namespace=namespace,
                        filename=sql_file.name,
                    )
                    new_count += 1
        finally:
            await conn.execute("SELECT pg_advisory_unlock($1)", _LOCK_ID)

    logger.info("migrations_complete", applied_new=new_count)
