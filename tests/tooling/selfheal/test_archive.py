from __future__ import annotations

import gzip
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio

from tooling.selfheal.archive import (
    archive_open_repair_records,
    dump_selfheal_db,
    prune_dumps,
)
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.store import SelfhealStore

NOW = datetime(2026, 7, 22, tzinfo=UTC)


@pytest_asyncio.fixture
async def store(selfheal_pool: asyncpg.Pool) -> SelfhealStore:
    await run_selfheal_migrations(selfheal_pool)
    return SelfhealStore(selfheal_pool)


async def _repair(
    pool: asyncpg.Pool, *, status: str, transcript: Path | None, session_id: str
) -> int:
    source = (
        {"transcript_path": str(transcript), "session_id": session_id}
        if transcript is not None
        else {"session_id": session_id}
    )
    # The queue contract binds an `open` row to a real artifact + a
    # prescription + a parseable probe, so the fixture supplies all three.
    artifact_id = await pool.fetchval(
        "INSERT INTO artifacts (path, world, kind) "
        "VALUES ('art/archive-' || $1 || '.md', 'dev', 'rule') "
        "ON CONFLICT DO NOTHING RETURNING id",
        session_id,
    )
    repair_id: int = await pool.fetchval(
        "INSERT INTO repairs (found_by, repair_class, red_evidence, status, "
        "source_session, artifact_id, action, probe) "
        "VALUES ('checker', 'x', 'evidence', $1, $2, $3, 'fix the thing', "
        "'cmd: true') RETURNING id",
        status,
        source,
        artifact_id,
    )
    return repair_id


def _transcript(tmp_path: Path, name: str) -> Path:
    path = tmp_path / f"{name}.jsonl"
    path.write_text(json.dumps({"type": "assistant"}) + "\n", encoding="utf-8")
    return path


async def test_archive_copies_the_transcript_and_stamps_meta(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    source = _transcript(tmp_path, "s1")
    repair_id = await _repair(
        selfheal_pool, status="open", transcript=source, session_id="s1"
    )
    backups = tmp_path / "backups"

    copied = await archive_open_repair_records(
        selfheal_pool, store, projects_dir=tmp_path, backups_dir=backups
    )

    assert copied == 1
    assert (backups / "records" / "s1.jsonl").is_file()
    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert meta["archived_path"] == str(backups / "records" / "s1.jsonl")


async def test_archive_keeps_a_shadowing_repairs_transcript(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """A mid-ladder repair is unfinished for up to 8 weeks while the CLI's
    cleanupPeriodDays is 30 — without the copy, a disagreement's diagnosing
    fixer would find the transcript already gone (hook-shadow C15)."""
    source = _transcript(tmp_path, "s-shadow")
    repair_id = await _repair(
        selfheal_pool, status="shadowing", transcript=source, session_id="s-shadow"
    )
    backups = tmp_path / "backups"

    copied = await archive_open_repair_records(
        selfheal_pool, store, projects_dir=tmp_path, backups_dir=backups
    )

    assert copied == 1
    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert meta["archived_path"] == str(backups / "records" / "s-shadow.jsonl")


async def test_archive_is_idempotent(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    source = _transcript(tmp_path, "s1")
    await _repair(selfheal_pool, status="waiting", transcript=source, session_id="s1")
    backups = tmp_path / "backups"

    first = await archive_open_repair_records(
        selfheal_pool, store, projects_dir=tmp_path, backups_dir=backups
    )
    second = await archive_open_repair_records(
        selfheal_pool, store, projects_dir=tmp_path, backups_dir=backups
    )

    assert (first, second) == (1, 0)


async def test_archive_skips_a_vanished_transcript(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    # the 30-day cleanupPeriodDays race is exactly why we copy at all
    await _repair(
        selfheal_pool,
        status="open",
        transcript=tmp_path / "gone.jsonl",
        session_id="gone",
    )
    backups = tmp_path / "backups"

    copied = await archive_open_repair_records(
        selfheal_pool, store, projects_dir=tmp_path, backups_dir=backups
    )

    assert copied == 0


async def test_archive_only_covers_unfinished_repairs(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    await _repair(
        selfheal_pool,
        status="fixed",
        transcript=_transcript(tmp_path, "done"),
        session_id="done",
    )
    await _repair(
        selfheal_pool,
        status="proposal",
        transcript=_transcript(tmp_path, "todo"),
        session_id="todo",
    )
    backups = tmp_path / "backups"

    copied = await archive_open_repair_records(
        selfheal_pool, store, projects_dir=tmp_path, backups_dir=backups
    )

    assert copied == 1
    assert (backups / "records" / "todo.jsonl").is_file()
    assert not (backups / "records" / "done.jsonl").exists()


async def test_archive_skips_rows_without_a_transcript_path(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    await _repair(selfheal_pool, status="open", transcript=None, session_id="s1")
    backups = tmp_path / "backups"

    copied = await archive_open_repair_records(
        selfheal_pool, store, projects_dir=tmp_path, backups_dir=backups
    )

    assert copied == 0


def test_dump_writes_a_nonempty_gzip(tmp_path: Path) -> None:
    dsn = os.environ.get("DATABASE_TEST_ADMIN_URL")
    if not dsn:
        pytest.skip("DATABASE_TEST_ADMIN_URL not set")
    backups = tmp_path / "backups"

    dump = dump_selfheal_db(backups_dir=backups, database="postgres", now=NOW, dsn=dsn)

    assert dump is not None
    assert dump.name == "selfheal-2026-07-22.sql.gz"
    with gzip.open(dump, "rt", encoding="utf-8") as handle:
        assert "PostgreSQL database dump" in handle.read(4000)


def test_dump_fails_soft_on_a_bad_database(tmp_path: Path) -> None:
    dsn = os.environ.get("DATABASE_TEST_ADMIN_URL")
    if not dsn:
        pytest.skip("DATABASE_TEST_ADMIN_URL not set")

    dump = dump_selfheal_db(
        backups_dir=tmp_path / "backups",
        database="no_such_database_here",
        now=NOW,
        dsn=dsn,
    )

    assert dump is None


def test_dump_fails_soft_when_pg_dump_is_missing(tmp_path: Path) -> None:
    dump = dump_selfheal_db(
        backups_dir=tmp_path / "backups",
        database="selfheal",
        now=NOW,
        pg_dump_bin=str(tmp_path / "no-such-pg_dump"),
    )

    assert dump is None


def test_prune_keeps_the_newest_dumps(tmp_path: Path) -> None:
    backups = tmp_path / "backups"
    backups.mkdir()
    for day in range(1, 11):
        (backups / f"selfheal-2026-07-{day:02d}.sql.gz").write_text("x")

    removed = prune_dumps(backups, keep=8)

    kept = sorted(p.name for p in backups.glob("selfheal-*.sql.gz"))
    assert removed == 2
    assert len(kept) == 8
    assert kept[0] == "selfheal-2026-07-03.sql.gz"
    assert kept[-1] == "selfheal-2026-07-10.sql.gz"


def test_prune_is_a_noop_below_the_retention(tmp_path: Path) -> None:
    backups = tmp_path / "backups"
    backups.mkdir()
    (backups / "selfheal-2026-07-01.sql.gz").write_text("x")

    assert prune_dumps(backups, keep=8) == 0


def test_prune_tolerates_a_missing_dir(tmp_path: Path) -> None:
    assert prune_dumps(tmp_path / "nope", keep=8) == 0
