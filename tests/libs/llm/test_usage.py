"""LlmUsageRecorder — 100 %-coverage accounting write, narrow swallow (real PG)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import asyncpg
import pytest

from libs.llm.usage import LlmUsageRecorder
from libs.models.enums import LlmProvider, LlmPurpose, Surface

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_record_writes_row(test_pool: asyncpg.Pool, cleanup_pg: None) -> None:
    rec = LlmUsageRecorder(test_pool)
    await rec.record(
        provider=LlmProvider.GEMINI,
        surface=Surface.LAB_OPERATOR,
        contact_id=None,
        tokens_in=100,
        tokens_out=20,
        cost_usd=0.0012,
        purpose=LlmPurpose.VISION,
    )
    row = await test_pool.fetchrow(
        "SELECT * FROM call_bot.llm_usage ORDER BY id DESC LIMIT 1"
    )
    assert row is not None
    assert row["provider"] == "gemini"
    assert row["tokens_in"] == 100
    assert row["tokens_out"] == 20
    assert float(row["cost_usd"]) == pytest.approx(0.0012)
    assert row["purpose"] == "vision"


@pytest.mark.parametrize(
    "exc",
    [asyncpg.PostgresError("down"), asyncpg.InterfaceError("closed")],
)
async def test_record_swallows_db_error(exc: Exception) -> None:
    pool = AsyncMock()
    pool.execute.side_effect = exc
    rec = LlmUsageRecorder(pool)
    # Must NOT raise — accounting must never break the vision path.
    await rec.record(
        provider=LlmProvider.GEMINI,
        surface=Surface.LAB_OPERATOR,
        contact_id=1,
        tokens_in=1,
        tokens_out=1,
        cost_usd=0.0,
        purpose=LlmPurpose.VISION,
    )
