"""LAB1 migration regression — lab_sends/lab_events + sweep index present."""

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_lab_tables_present(db_pool: asyncpg.Pool) -> None:
    for table in ("lab_sends", "lab_events"):
        exists = await db_pool.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
            "WHERE table_schema='call_bot' AND table_name=$1)",
            table,
        )
        assert exists is True, f"call_bot.{table} missing"


async def test_lab_sweep_index_present(db_pool: asyncpg.Pool) -> None:
    exists = await db_pool.fetchval(
        "SELECT EXISTS(SELECT 1 FROM pg_indexes WHERE schemaname='call_bot' "
        "AND indexname='idx_lab_sends_sweep')"
    )
    assert exists is True
