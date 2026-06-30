"""Integration tests for ContactRepository.mark_in_program_on_conn (Phase S6.6).

Real-DB tests via the session-scoped `test_pool`. Verifies:
  * `status='in_program'` after the UPDATE.
  * `in_program_at` non-NULL after the UPDATE (column added in
    `db/migrations/potential/002_unique_finalization.sql`).
  * Statement runs INSIDE an open `conn.transaction()` — rollback on raise.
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
from apps.call_bot.repositories.protocols import ContactInProgramWriter  # noqa: E402


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    """Apply migrations once.

    The `in_program_at` column lives in `002_unique_finalization.sql`.
    """
    await run_migrations(test_pool)


class TestProtocolImpl:
    def test_implements_in_program_writer(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactInProgramWriter)


class TestMarkInProgramOnConn:
    async def test_sets_status_and_timestamp(
        self,
        repo: ContactRepository,
        test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool, name="JoinTest")

        async with test_pool.acquire() as conn, conn.transaction():
            await repo.mark_in_program_on_conn(conn, contact.id)

        row = await test_pool.fetchrow(
            "SELECT status, in_program_at FROM call_bot.contacts WHERE id = $1",
            contact.id,
        )
        assert row is not None
        assert row["status"] == "in_program"
        assert row["in_program_at"] is not None

    async def test_rolls_back_on_explicit_raise(
        self,
        repo: ContactRepository,
        test_pool: asyncpg.Pool,
    ) -> None:
        """Statement runs inside caller-supplied transaction — raising rolls back."""
        contact = await create_test_contact_pg(test_pool, name="RollbackTest")

        with pytest.raises(RuntimeError, match="boom"):
            async with test_pool.acquire() as conn, conn.transaction():
                await repo.mark_in_program_on_conn(conn, contact.id)
                # Force rollback to verify atomicity.
                msg = "boom"
                raise RuntimeError(msg)

        row = await test_pool.fetchrow(
            "SELECT status, in_program_at FROM call_bot.contacts WHERE id = $1",
            contact.id,
        )
        assert row is not None
        # Status unchanged, timestamp untouched.
        assert row["status"] != "in_program"
        assert row["in_program_at"] is None

    async def test_idempotent_on_already_in_program(
        self,
        repo: ContactRepository,
        test_pool: asyncpg.Pool,
    ) -> None:
        """Calling twice succeeds (UPDATE always runs); second call refreshes ts."""
        contact = await create_test_contact_pg(test_pool, name="IdempotentTest")

        async with test_pool.acquire() as conn, conn.transaction():
            await repo.mark_in_program_on_conn(conn, contact.id)
        first_ts = await test_pool.fetchval(
            "SELECT in_program_at FROM call_bot.contacts WHERE id = $1",
            contact.id,
        )

        async with test_pool.acquire() as conn, conn.transaction():
            await repo.mark_in_program_on_conn(conn, contact.id)
        second_ts = await test_pool.fetchval(
            "SELECT in_program_at FROM call_bot.contacts WHERE id = $1",
            contact.id,
        )

        assert first_ts is not None
        assert second_ts is not None
        # Second timestamp is >= first (same `now()` is allowed at same tick).
        assert second_ts >= first_ts
