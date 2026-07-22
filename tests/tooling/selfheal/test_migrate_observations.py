from __future__ import annotations

from pathlib import Path

import asyncpg
import pytest_asyncio

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.migrate_observations import migrate_observations, parse_log
from tooling.selfheal.store import SelfhealStore

_TABLE = """\
# Process observations

## Log

| St | Date | Context | Trigger | Observation → idea | Resolution |
|---|---|---|---|---|---|
| ⏳ | 2026-07-12 | dry-3 Post-work | rule-unclear | the branch needs a rule | — |
| 📌 | 2026-07-04 | retro-apply | gate-friction | guard fires on quotes | seen:2 |
| ✅ | 2026-07-05 | 1g Post-work | test-blindspot | handled | RESOLVED: shipped |
"""


@pytest_asyncio.fixture
async def store(selfheal_pool: asyncpg.Pool) -> SelfhealStore:
    await run_selfheal_migrations(selfheal_pool)
    return SelfhealStore(selfheal_pool)


def test_parse_log_takes_open_rows_only() -> None:
    rows = parse_log(_TABLE)

    assert [r.mark for r in rows] == ["⏳", "📌"]
    assert rows[0].trigger == "rule-unclear"
    assert rows[0].text == "the branch needs a rule"
    assert rows[1].resolution == "seen:2"


def test_parse_log_ignores_the_header_and_separator() -> None:
    assert all(r.mark in ("⏳", "📌") for r in parse_log(_TABLE))


def test_parse_log_tolerates_a_pipe_inside_the_prose() -> None:
    table = "| ⏳ | 2026-07-12 | ctx | rule-gap | see `a | b` in the code | — |\n"

    rows = parse_log(table)

    assert len(rows) == 1
    assert "a | b" in rows[0].text


def test_parse_log_is_empty_for_a_table_free_document() -> None:
    assert parse_log("# nothing here\n\njust prose\n") == ()


async def test_migration_seeds_open_rows_as_proposals(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    source = tmp_path / "accumulator.md"
    source.write_text(_TABLE, encoding="utf-8")

    inserted = await migrate_observations(selfheal_pool, source)

    assert inserted == 2
    rows = await selfheal_pool.fetch(
        "SELECT repair_class, status, red_evidence, meta FROM repairs ORDER BY id"
    )
    assert [r["status"] for r in rows] == ["proposal", "proposal"]
    assert [r["repair_class"] for r in rows] == ["rule-unclear", "gate-friction"]
    assert rows[0]["meta"]["migrated_from"] == "markdown accumulator (ф4)"
    assert rows[0]["meta"]["observed_at"] == "2026-07-12"
    assert rows[1]["meta"]["seen"] == 2


async def test_migration_is_idempotent(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    source = tmp_path / "accumulator.md"
    source.write_text(_TABLE, encoding="utf-8")

    first = await migrate_observations(selfheal_pool, source)
    second = await migrate_observations(selfheal_pool, source)

    assert (first, second) == (2, 0)
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 2


async def test_migration_fails_soft_on_a_missing_source(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    assert await migrate_observations(selfheal_pool, tmp_path / "gone.md") == 0
