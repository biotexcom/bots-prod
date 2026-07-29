"""fix-2 §4.11 — the boot sweep: a card can never lie past one restart."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path

import asyncpg
import pytest
import structlog.testing

from apps.potential.repositories.unfinished_confirms_repo import (
    UnfinishedConfirmsRepo,
)
from apps.potential.services.stale_confirms import page_stale_confirms

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _seed_trace(
    pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
    *,
    age_seconds: int,
) -> int:
    await make_manager(telegram_id=8600100901, pseudonym="Malika")
    contact_id = await make_contact(id=9301, assigned_to=8600100901)
    row_id = await UnfinishedConfirmsRepo(pool).insert(
        contact_id=contact_id,
        manager_id=8600100901,
        facts={"appointment_date": "2026-08-04"},
        confirm_msg_id=777,
    )
    await pool.execute(
        "UPDATE call_bot.unfinished_confirms"
        " SET created_at = now() - make_interval(secs => $2) WHERE id = $1",
        row_id,
        age_seconds,
    )
    return row_id


async def test_a_confirm_killed_mid_flight_pages_on_the_next_boot(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    row_id = await _seed_trace(pg_pool, make_manager, make_contact, age_seconds=600)
    with structlog.testing.capture_logs() as logs:
        assert await page_stale_confirms(pg_pool) == 1
    paged = [e for e in logs if e["event"] == "unfinished_confirm_stale"]
    assert len(paged) == 1
    # ERROR is what reaches the Telegram error topic (logging.md §5).
    assert paged[0]["log_level"] == "error"
    assert paged[0]["row_id"] == row_id
    assert paged[0]["manager_id"] == 8600100901
    assert paged[0]["confirm_msg_id"] == 777


async def test_a_confirm_still_in_flight_is_not_paged(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    """A press that happened seconds ago is WORKING, not stale."""
    await _seed_trace(pg_pool, make_manager, make_contact, age_seconds=5)
    with structlog.testing.capture_logs() as logs:
        assert await page_stale_confirms(pg_pool) == 0
    assert not [e for e in logs if e["event"] == "unfinished_confirm_stale"]


async def test_a_clean_boot_pages_nothing(pg_pool: asyncpg.Pool) -> None:
    assert await page_stale_confirms(pg_pool) == 0


async def test_a_db_hiccup_never_blocks_boot() -> None:
    """The sweep is a safety net, not a precondition — the bot must start."""

    class _DeadPool:
        async def fetch(self, *a: object, **k: object) -> list[object]:
            raise asyncpg.PostgresError("down")

    with structlog.testing.capture_logs() as logs:
        assert await page_stale_confirms(_DeadPool()) == 0
    assert any(e["event"] == "unfinished_confirm_sweep_failed" for e in logs)
    # the flow announces itself either way (logging.md §13 pairing)
    assert any(e["event"] == "unfinished_confirm_sweep_started" for e in logs)


def test_boot_pages_only_after_the_error_handler_exists() -> None:
    """The sweep's ERROR pages ARE its purpose — logging dispatches only to
    handlers attached at emission time, so `page_stale_confirms` must run
    AFTER `setup_telegram_error_handler` in the boot order (post-work
    reviewer finding: it used to page into the void on every boot)."""
    src = Path("main.py").read_text(encoding="utf-8")
    handler_at = src.index("setup_telegram_error_handler(")
    sweep_at = src.index("await page_stale_confirms(")
    assert handler_at < sweep_at
