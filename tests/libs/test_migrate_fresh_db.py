"""Fresh-database migration regression tests.

Reproduces the 2026-05-29 fresh-deploy crash: run_migrations applied call_bot
fully (001-006) before potential, but call_bot/005 touches candidate_events,
which potential/001 creates later -> UndefinedTableError on an empty DB.

These tests run against a THROWAWAY database (created + dropped per test), not
the shared bots_test schema, so a from-scratch migrate cannot disturb other
xdist workers. The runner (db/migrate.py) is hardcoded to the call_bot schema,
so a separate database — not a separate schema — is the only clean isolation.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations
from libs.providers.infra import _init_connection

# Worker-unique name so parallel xdist workers never collide. Identifier is a
# controlled internal constant (alnum + underscore) — safe to interpolate into
# DDL, which cannot use $1 placeholders for database names.
_FRESH_DB = f"bots_test_freshmig_{os.environ.get('PYTEST_XDIST_WORKER', 'main')}"


@pytest_asyncio.fixture
async def fresh_db_pool() -> AsyncIterator[asyncpg.Pool]:
    """Create a brand-new empty database, yield a pool to it, drop it after."""
    dsn = os.environ.get("DATABASE_TEST_URL")
    if not dsn:
        pytest.skip("DATABASE_TEST_URL not set")

    # CREATE/DROP DATABASE must run outside a transaction and from a different
    # (maintenance) database. asyncpg explicit kwargs override the DSN's dbname.
    admin = await asyncpg.connect(dsn=dsn, database="postgres")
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
        init=_init_connection,
    )
    try:
        yield pool
    finally:
        await pool.close()
        admin = await asyncpg.connect(dsn=dsn, database="postgres")
        try:
            await admin.execute(f'DROP DATABASE IF EXISTS "{_FRESH_DB}" WITH (FORCE)')
        finally:
            await admin.close()


async def test_fresh_db_migrations_complete(fresh_db_pool: asyncpg.Pool) -> None:
    """run_migrations on an empty DB completes and applies every migration.

    Regression for the 2026-05-29 fresh-deploy crash (UndefinedTableError on
    call_bot/005 because candidate_events did not exist yet).
    """
    await run_migrations(fresh_db_pool)  # must not raise

    applied = await fresh_db_pool.fetchval(
        "SELECT count(*) FROM call_bot.applied_migrations"
    )
    assert applied == 58  # 26 call_bot + 6 potential + 11 lab + 12 conduit + 3 doctor
    # (lab-acceptance-queue T21: +call_bot/027 rooms — the two-language group pair;
    #  T22 and T23 take this to 58 and 59 as their own migrations land)
    # (fix-2b: +call_bot/022 drop-topic-cols, +lab/007 slotted-file-id index)
    # (ф2 capture: +conduit/006 brain_dialogs + brain_dialog_turns)
    # (ф4 core: +call_bot/023 doctor registry, +doctor/001 doctor_cases pair)
    # (ф5а: +doctor/002 group_db_id + thread index, +lab/008 thread index)
    # (ф5а post-work: +doctor/003 group_db_id FK index — database.md §1)
    # (f7 observer: +conduit/007 observer_proposals fate table)
    # (f8a: +conduit/009 designated-presser columns)
    # (f8b: +conduit/010 delivered_refs deliveries map)
    # (fix-2 §4.11: +potential/004 unfinished_confirms — dropped again by
    #  potential/005 when fix-3 §4.6 made the ✅ press synchronous)
    # (f8c: +lab/009 queue source_message_id — restart-safe outcome reply anchor)
    # (fix-3 §4.2: +lab/011 drops note_uz — the send-time lab note is gone)

    for table in (
        "contacts",
        "contacts_trash",
        "contact_phones",
        "contact_phones_trash",
        "managers",
        "candidate_events",
        "lab_sends",
        "lab_events",
        "lab_intake_queue",
        "files",
        "llm_usage",
        "doctor_groups",
        "doctor_partners",
        "nurses",
        "doctor_cases",
        "doctor_case_events",
    ):
        exists = await fresh_db_pool.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'call_bot' AND table_name = $1)",
            table,
        )
        assert exists is True, f"call_bot.{table} missing after fresh migrate"


async def test_fresh_db_has_finalized_index(fresh_db_pool: asyncpg.Pool) -> None:
    """idx_events_finalized exists after a from-scratch migrate."""
    await run_migrations(fresh_db_pool)

    exists = await fresh_db_pool.fetchval(
        "SELECT EXISTS(SELECT 1 FROM pg_indexes "
        "WHERE schemaname = 'call_bot' AND indexname = 'idx_events_finalized')"
    )
    assert exists is True


async def test_fresh_db_event_survives_contact_delete(
    fresh_db_pool: asyncpg.Pool,
) -> None:
    """Deleting a contact must NOT cascade-delete its candidate_events.

    On a fresh DB potential/001 creates candidate_events; call_bot/005's
    FK-drop ran earlier (table absent) and was skipped. If potential/001 kept
    the ON DELETE CASCADE FK, move_to_trash (which DELETEs from contacts) would
    wipe the event log — the exact failure 005 exists to prevent.
    """
    await run_migrations(fresh_db_pool)

    contact_id = await fresh_db_pool.fetchval(
        "INSERT INTO call_bot.contacts (name) VALUES ('Fresh') RETURNING id"
    )
    await fresh_db_pool.execute(
        "INSERT INTO call_bot.candidate_events (contact_id, event_type) "
        "VALUES ($1, 'added_to_pipeline')",
        contact_id,
    )

    await fresh_db_pool.execute(
        "DELETE FROM call_bot.contacts WHERE id = $1", contact_id
    )

    surviving = await fresh_db_pool.fetchval(
        "SELECT count(*) FROM call_bot.candidate_events WHERE contact_id = $1",
        contact_id,
    )
    assert surviving == 1
