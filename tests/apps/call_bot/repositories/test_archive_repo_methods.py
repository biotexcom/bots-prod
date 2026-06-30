"""Integration tests for ContactRepository archive helpers (Phase S6.8).

Real-DB tests via the session-scoped `test_pool`. Verifies:
  * `mark_archived_on_conn` sets `status='archived'` inside the supplied
    transaction.
  * `move_to_trash_on_conn` invokes the `move_to_trash` RPC inside the
    supplied transaction (preserves contact id per migration 005, copies the
    row to `contacts_trash`, deletes from `contacts`).
  * Both helpers honor the caller-owned `conn.transaction()`: raising inside
    the block rolls everything back.
  * The combined two-step flow (status flip + RPC) atomically lands the row
    in `contacts_trash` with the SAME id while removing it from `contacts`.
"""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


from apps.call_bot.repositories.contact_repo import ContactRepository  # noqa: E402
from apps.call_bot.repositories.protocols import ContactArchiveWriter  # noqa: E402


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    """Apply migrations once. Migration 005 is required for id-preserve."""
    await run_migrations(test_pool)


class TestProtocolImpl:
    def test_implements_contact_archive_writer(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactArchiveWriter)


class TestMarkArchivedOnConn:
    async def test_sets_status_to_archived(
        self,
        repo: ContactRepository,
        test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool, name="ArchTest1")

        async with test_pool.acquire() as conn, conn.transaction():
            await repo.mark_archived_on_conn(conn, contact.id)

        row = await test_pool.fetchrow(
            "SELECT status FROM call_bot.contacts WHERE id = $1",
            contact.id,
        )
        assert row is not None
        assert row["status"] == "archived"

    async def test_rolls_back_on_explicit_raise(
        self,
        repo: ContactRepository,
        test_pool: asyncpg.Pool,
    ) -> None:
        """Statement runs inside caller-supplied transaction — raising rolls back."""
        contact = await create_test_contact_pg(test_pool, name="ArchRollback")

        with pytest.raises(RuntimeError, match="boom"):
            async with test_pool.acquire() as conn, conn.transaction():
                await repo.mark_archived_on_conn(conn, contact.id)
                msg = "boom"
                raise RuntimeError(msg)

        row = await test_pool.fetchrow(
            "SELECT status FROM call_bot.contacts WHERE id = $1",
            contact.id,
        )
        assert row is not None
        assert row["status"] != "archived"


class TestMoveToTrashOnConn:
    async def test_moves_row_with_preserved_id(
        self,
        repo: ContactRepository,
        test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool, name="TrashTest1")

        async with test_pool.acquire() as conn, conn.transaction():
            await repo.move_to_trash_on_conn(
                conn,
                contact.id,
                reason="archived_by_manager",
                by=8888,
            )

        live = await test_pool.fetchrow(
            "SELECT id FROM call_bot.contacts WHERE id = $1",
            contact.id,
        )
        assert live is None, "contact must be deleted from contacts"

        trash = await test_pool.fetchrow(
            "SELECT id, trash_reason, trashed_by FROM call_bot.contacts_trash "
            "WHERE id = $1",
            contact.id,
        )
        assert trash is not None
        # Same id (per migration 005).
        assert trash["id"] == contact.id
        assert trash["trash_reason"] == "archived_by_manager"
        assert trash["trashed_by"] == 8888

    async def test_rolls_back_on_explicit_raise(
        self,
        repo: ContactRepository,
        test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool, name="TrashRollback")

        with pytest.raises(RuntimeError, match="boom"):
            async with test_pool.acquire() as conn, conn.transaction():
                await repo.move_to_trash_on_conn(
                    conn,
                    contact.id,
                    reason="archived_by_manager",
                    by=8888,
                )
                msg = "boom"
                raise RuntimeError(msg)

        # Contact still in contacts (txn rolled back).
        live = await test_pool.fetchrow(
            "SELECT id FROM call_bot.contacts WHERE id = $1",
            contact.id,
        )
        assert live is not None
        # Contact NOT in contacts_trash either.
        trash = await test_pool.fetchrow(
            "SELECT id FROM call_bot.contacts_trash WHERE id = $1",
            contact.id,
        )
        assert trash is None


class TestCombinedAtomicArchive:
    async def test_status_flip_plus_trash_in_one_txn(
        self,
        repo: ContactRepository,
        test_pool: asyncpg.Pool,
    ) -> None:
        """Real ArchiveService composes mark_archived + move_to_trash atomically.

        Mirrors the production transaction body. Asserts that after the
        commit the row is gone from `contacts` and present in `contacts_trash`
        with the SAME id (proving the chain is atomic and the
        move_to_trash function honors the preserved-id contract).
        """
        contact = await create_test_contact_pg(test_pool, name="CombinedAtomic")

        async with test_pool.acquire() as conn, conn.transaction():
            await repo.mark_archived_on_conn(conn, contact.id)
            await repo.move_to_trash_on_conn(
                conn,
                contact.id,
                reason="archived_by_manager",
                by=4242,
            )

        live = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.contacts WHERE id = $1",
            contact.id,
        )
        assert live == 0

        trashed_id = await test_pool.fetchval(
            "SELECT id FROM call_bot.contacts_trash WHERE id = $1",
            contact.id,
        )
        assert trashed_id == contact.id
