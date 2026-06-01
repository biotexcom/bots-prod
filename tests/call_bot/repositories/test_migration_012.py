"""Verify Phase 84 trash surrogate-key migration (012).

Locks the schema invariants the bugfix depends on, so a future migration
cannot silently re-introduce the trash-button crash:
  * contacts_trash.trash_id is the PRIMARY KEY and an IDENTITY column;
  * contacts_trash.id is NO LONGER part of any unique/PK constraint
    (the whole point — a contact number may have many archival rows);
  * idx_contacts_trash_contact_number on contacts_trash (id) exists and is
    NON-unique (read paths still query by the contact number);
  * contact_phones_trash's foreign key now references contacts_trash(trash_id).
"""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    """Idempotent — already-applied migrations are skipped."""
    await run_migrations(test_pool)


class TestMigration012SchemaInvariants:
    async def test_trash_id_is_primary_key(self, test_pool: asyncpg.Pool) -> None:
        cols = await test_pool.fetch(
            """SELECT a.attname
               FROM pg_constraint c
               JOIN pg_attribute a
                 ON a.attrelid = c.conrelid AND a.attnum = ANY (c.conkey)
               WHERE c.conrelid = 'call_bot.contacts_trash'::regclass
                 AND c.contype = 'p'"""
        )
        names = {r["attname"] for r in cols}
        assert names == {"trash_id"}, (
            f"contacts_trash PK should be (trash_id), got {sorted(names)}"
        )

    async def test_trash_id_is_identity(self, test_pool: asyncpg.Pool) -> None:
        is_identity = await test_pool.fetchval(
            """SELECT is_identity FROM information_schema.columns
               WHERE table_schema = 'call_bot'
                 AND table_name = 'contacts_trash'
                 AND column_name = 'trash_id'"""
        )
        assert is_identity == "YES", (
            f"contacts_trash.trash_id should be IDENTITY, got {is_identity!r}"
        )

    async def test_id_is_not_unique(self, test_pool: asyncpg.Pool) -> None:
        """The original contact number must NOT be in any unique/PK constraint —
        re-archiving a colliding id is the bug this migration fixes."""
        constrained = await test_pool.fetch(
            """SELECT a.attname
               FROM pg_constraint c
               JOIN pg_attribute a
                 ON a.attrelid = c.conrelid AND a.attnum = ANY (c.conkey)
               WHERE c.conrelid = 'call_bot.contacts_trash'::regclass
                 AND c.contype IN ('p', 'u')"""
        )
        names = {r["attname"] for r in constrained}
        assert "id" not in names, (
            f"contacts_trash.id must not be unique after 012, but it is "
            f"constrained by a unique/primary-key constraint: {sorted(names)}"
        )

    async def test_contact_number_index_exists_and_is_not_unique(
        self, test_pool: asyncpg.Pool
    ) -> None:
        indexdef = await test_pool.fetchval(
            """SELECT indexdef FROM pg_indexes
               WHERE schemaname = 'call_bot'
                 AND indexname = 'idx_contacts_trash_contact_number'"""
        )
        assert indexdef is not None, (
            "idx_contacts_trash_contact_number missing after migration 012"
        )
        assert "UNIQUE" not in indexdef.upper(), (
            f"idx_contacts_trash_contact_number must be non-unique, got: {indexdef}"
        )

    async def test_phones_fk_references_trash_id(self, test_pool: asyncpg.Pool) -> None:
        referenced = await test_pool.fetch(
            """SELECT a.attname
               FROM pg_constraint c
               JOIN pg_attribute a
                 ON a.attrelid = c.confrelid AND a.attnum = ANY (c.confkey)
               WHERE c.conrelid = 'call_bot.contact_phones_trash'::regclass
                 AND c.contype = 'f'
                 AND c.confrelid = 'call_bot.contacts_trash'::regclass"""
        )
        names = {r["attname"] for r in referenced}
        assert names == {"trash_id"}, (
            f"contact_phones_trash FK should reference contacts_trash(trash_id), "
            f"got {sorted(names)}"
        )
