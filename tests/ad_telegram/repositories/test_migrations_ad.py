"""Integration: AD2 migrations applied against real local Postgres."""

from __future__ import annotations

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

from db.migrate import run_migrations  # noqa: E402


async def _col_exists(pool: asyncpg.Pool, table: str, column: str) -> bool:
    return bool(
        await pool.fetchval(
            """SELECT EXISTS (
                   SELECT 1 FROM information_schema.columns
                   WHERE table_schema = 'call_bot'
                     AND table_name = $1 AND column_name = $2)""",
            table,
            column,
        )
    )


async def test_source_and_first_called_columns_exist(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    assert await _col_exists(test_pool, "contacts", "source")
    assert await _col_exists(test_pool, "contacts", "ad_first_called_at")
    assert await _col_exists(test_pool, "contacts_trash", "source")
    assert await _col_exists(test_pool, "contacts_trash", "ad_first_called_at")


async def test_receives_ad_leads_column_defaults_false(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    assert await _col_exists(test_pool, "managers", "receives_ad_leads")
    tg_id = 9_100_000_001
    await test_pool.execute(
        "INSERT INTO call_bot.managers (telegram_id, pseudonym, role)"
        " VALUES ($1, 'RR-default', 'trainee')",
        tg_id,
    )
    flag = await test_pool.fetchval(
        "SELECT receives_ad_leads FROM call_bot.managers WHERE telegram_id = $1",
        tg_id,
    )
    assert flag is False


async def test_move_to_trash_copies_source_and_first_called(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    cid = await test_pool.fetchval(
        """INSERT INTO call_bot.contacts (name, status, source, ad_first_called_at)
           VALUES ('Trash Ad', 'called', 'telegram_ad', now()) RETURNING id"""
    )
    await test_pool.execute("SELECT call_bot.move_to_trash($1, 'no_answer', 0)", cid)
    row = await test_pool.fetchrow(
        "SELECT source, ad_first_called_at FROM call_bot.contacts_trash"
        " WHERE name = 'Trash Ad' ORDER BY id DESC LIMIT 1"
    )
    assert row is not None
    assert row["source"] == "telegram_ad"
    assert row["ad_first_called_at"] is not None
