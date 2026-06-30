"""Conn-aware contact writers for atomic pipeline entry."""

from __future__ import annotations

import asyncpg
import pytest

from apps.call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from apps.call_bot.repositories.contact_repo import ContactRepository
from apps.call_bot.repositories.protocols import ContactPipelineMarker
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def _make_contact(
    pool: asyncpg.Pool, *, status: str = "called", telegram_id: int = 777
) -> int:
    contact_id: int = await pool.fetchval(
        """INSERT INTO call_bot.contacts (name, status, assigned_to, noanswer_streak)
           VALUES ('Conn Test', $1, $2, 0) RETURNING id""",
        status,
        telegram_id,
    )
    return contact_id


class TestApplyDispositionOnConn:
    async def test_sets_status_and_disposition_in_txn(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        await run_migrations(test_pool)
        repo = ContactRepository(test_pool)
        contact_id = await _make_contact(test_pool)

        async with test_pool.acquire() as conn, conn.transaction():
            streak = await repo.apply_disposition_on_conn(
                conn,
                contact_id,
                status="hot",
                disposition="wants_program",
                disposition_by=777,
                reset_streak=True,
            )

        assert streak == 0
        row = await test_pool.fetchrow(
            "SELECT status, disposition FROM call_bot.contacts WHERE id = $1",
            contact_id,
        )
        assert row["status"] == "hot"
        assert row["disposition"] == "wants_program"


class TestSetPipelineAddedAtOnConn:
    async def test_sets_marker_non_null(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        await run_migrations(test_pool)
        repo = ContactRepository(test_pool)
        contact_id = await _make_contact(test_pool, status="hot")

        async with test_pool.acquire() as conn, conn.transaction():
            await repo.set_pipeline_added_at_on_conn(conn, contact_id)

        marker = await test_pool.fetchval(
            "SELECT pipeline_added_at FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert marker is not None

    async def test_repo_is_runtime_checkable_marker(
        self, test_pool: asyncpg.Pool
    ) -> None:
        assert isinstance(ContactRepository(test_pool), ContactPipelineMarker)


class TestCreateContactOnConn:
    async def test_inserts_hot_manually_added_without_marker(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        await run_migrations(test_pool)
        repo = ContactRepository(test_pool)

        async with test_pool.acquire() as conn, conn.transaction():
            contact_id = await repo.create_contact_on_conn(
                conn, name="New Lady", telegram_id=777, age=30, has_uz_phone=False
            )

        row = await test_pool.fetchrow(
            """SELECT status, disposition, assigned_to, pipeline_added_at, age
               FROM call_bot.contacts WHERE id = $1""",
            contact_id,
        )
        assert row["status"] == "hot"
        assert row["disposition"] == "manually_added"
        assert row["assigned_to"] == 777
        assert row["age"] == 30
        assert row["pipeline_added_at"] is None  # R1: marker owned by record_on_conn


class TestReplacePhonesOnConn:
    async def test_replaces_within_txn(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        await run_migrations(test_pool)
        contact_repo = ContactRepository(test_pool)
        phone_repo = ContactPhoneRepository(test_pool)

        async with test_pool.acquire() as conn, conn.transaction():
            contact_id = await contact_repo.create_contact_on_conn(
                conn, name="Phones", telegram_id=777, has_uz_phone=False
            )
            await phone_repo.replace_phones_on_conn(
                conn,
                contact_id,
                [
                    {
                        "phone": "+998901234567",
                        "country_code": "UZ",
                        "is_primary": True,
                        "has_telegram": False,
                        "telegram_username": None,
                        "has_whatsapp": False,
                    }
                ],
            )

        phones = await phone_repo.get_by_contact_id(contact_id)
        assert len(phones) == 1
        assert phones[0].phone == "+998901234567"
