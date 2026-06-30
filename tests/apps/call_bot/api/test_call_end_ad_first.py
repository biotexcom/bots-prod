"""CALL_END webhook gates ad_first_called_at: system errors never burn it.

The first real call sets contacts.ad_first_called_at (it drives the AD3
top-of-batch priority + 📱 badge). The webhook handler skips mark_called for
system-error states (NOMONEY / BUSYOUT) — those must NOT consume the
first-call marker. Real outcomes (NOANSWER / ANSWER) do set it. This
exercises the gate in call_end.py through the real ContactRepository against
Postgres (the repo-level COALESCE is covered separately in
tests/call_bot/repositories/test_mark_called_ad_first.py).
"""

from unittest.mock import AsyncMock

import asyncpg
import pytest
import pytest_asyncio

from apps.call_bot.api.routes.call_end import handle_call_end
from apps.call_bot.models.unitalk import CallEndPayload
from apps.call_bot.repositories.contact_repo import ContactRepository
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.webhook_card_renderer import WebhookCardRenderer
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

_TELEGRAM_ID = 111222


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def _new_ad_contact(pool: asyncpg.Pool) -> int:
    return int(
        await pool.fetchval(
            "INSERT INTO call_bot.contacts (name, status, source) "
            "VALUES ('Ad', 'assigned', 'telegram_ad') RETURNING id"
        )
    )


def _payload(contact_id: int, state: str) -> CallEndPayload:
    return CallEndPayload.model_validate(
        {
            "event": "CALL_END",
            "call": {
                "id": 1,
                "state": state,
                "meta": f"{contact_id}:{_TELEGRAM_ID}",
                "from": "380505557182",
                "to": ["10000"],
                "secondsFullTime": 5,
                "secondsTalk": 0,
                "cause": 16,
                "direction": "OUT",
            },
        }
    )


async def _run(pool: asyncpg.Pool, contact_id: int, state: str) -> int:
    """Drive a CALL_END through the real handler + real repo; return HTTP status."""
    response = await handle_call_end(
        _payload(contact_id, state),
        call_state=AsyncMock(spec=RedisCallState),
        call_marker=ContactRepository(pool),
        renderer=AsyncMock(spec=WebhookCardRenderer),
    )
    return int(response.status_code)


@pytest.mark.parametrize("state", ["NOMONEY", "BUSYOUT"])
async def test_system_error_does_not_set_ad_first_called_at(
    test_pool: asyncpg.Pool, state: str
) -> None:
    contact_id = await _new_ad_contact(test_pool)
    try:
        assert await _run(test_pool, contact_id, state) == 200
        val = await test_pool.fetchval(
            "SELECT ad_first_called_at FROM call_bot.contacts WHERE id = $1",
            contact_id,
        )
        assert val is None  # gate skipped mark_called → marker untouched
    finally:
        await test_pool.execute(
            "DELETE FROM call_bot.contacts WHERE id = $1", contact_id
        )


@pytest.mark.parametrize("state", ["NOANSWER", "ANSWER"])
async def test_real_call_sets_ad_first_called_at(
    test_pool: asyncpg.Pool, state: str
) -> None:
    contact_id = await _new_ad_contact(test_pool)
    try:
        assert await _run(test_pool, contact_id, state) == 200
        val = await test_pool.fetchval(
            "SELECT ad_first_called_at FROM call_bot.contacts WHERE id = $1",
            contact_id,
        )
        assert val is not None  # real call recorded the first touch
    finally:
        await test_pool.execute(
            "DELETE FROM call_bot.contacts WHERE id = $1", contact_id
        )
