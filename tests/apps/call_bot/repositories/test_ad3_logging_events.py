"""AD3 emits ad_first_call_recorded at INFO on the first ad-lead call."""

import asyncpg
import pytest
import pytest_asyncio
import structlog

from apps.call_bot.repositories.contact_repo import ContactRepository
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def test_ad_first_call_recorded_logged(test_pool: asyncpg.Pool) -> None:
    cap = structlog.testing.LogCapture()
    old = structlog.get_config()["processors"]
    structlog.configure(processors=[cap])
    try:
        repo = ContactRepository(test_pool)
        cid = await test_pool.fetchval(
            "INSERT INTO call_bot.contacts (name, status, source) "
            "VALUES ('Ad','assigned','telegram_ad') RETURNING id"
        )
        await repo.mark_called(cid, "NOANSWER", cause=16)
        assert any(e["event"] == "ad_first_call_recorded" for e in cap.entries)
    finally:
        structlog.configure(processors=old)
