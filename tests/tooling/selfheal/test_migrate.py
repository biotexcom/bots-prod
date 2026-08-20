from __future__ import annotations

from pathlib import Path

import asyncpg
import pytest

from tooling.selfheal.db import migrate as migrate_mod
from tooling.selfheal.db.migrate import run_selfheal_migrations

_TABLES = (
    "artifacts",
    "repairs",
    "package_updates",
    "metrics",
    "runs",
    "state",
)


#: How many migration files ship today — a hardcoded inventory, bumped by the
#: phase that adds a file (008: the hook-shadow `shadowing` status;
#: 009: artifacts.parent_id).
_MIGRATION_FILES = 10


async def test_fresh_migrate_creates_six_tables(
    selfheal_pool: asyncpg.Pool,
) -> None:
    applied = await run_selfheal_migrations(selfheal_pool)
    assert applied == _MIGRATION_FILES
    for table in _TABLES:
        exists = await selfheal_pool.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = $1)",
            table,
        )
        assert exists is True, f"{table} missing"


async def test_migrate_is_idempotent(selfheal_pool: asyncpg.Pool) -> None:
    assert await run_selfheal_migrations(selfheal_pool) == _MIGRATION_FILES
    assert await run_selfheal_migrations(selfheal_pool) == 0


async def test_migration_009_adds_parent_id_with_an_index(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """A3.2: the part -> head owner reference, plus its index.

    Postgres does not index a foreign key on its own (`postgres-patterns`
    CRITICAL 2), and every part lookup goes through this column.
    """
    await run_selfheal_migrations(selfheal_pool)

    column = await selfheal_pool.fetchval(
        "SELECT data_type FROM information_schema.columns "
        "WHERE table_name = 'artifacts' AND column_name = 'parent_id'"
    )
    index = await selfheal_pool.fetchval(
        "SELECT indexdef FROM pg_indexes "
        "WHERE tablename = 'artifacts' AND indexname = 'idx_artifacts_parent'"
    )

    assert column == "bigint"
    assert index is not None, "an FK column with no index (postgres-patterns #2)"


async def test_repairs_status_check_rejects_unknown(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)

    with pytest.raises(asyncpg.CheckViolationError):
        await selfheal_pool.execute(
            "INSERT INTO repairs (found_by, status) VALUES ($1, $2)",
            "checker",
            "bogus",
        )


async def test_a_reasoned_closed_row_is_accepted(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """The positive half of the close contract — a labelled, reasoned close."""
    await run_selfheal_migrations(selfheal_pool)
    rid = await selfheal_pool.fetchval(
        "INSERT INTO repairs (found_by, status, close_label, close_reason) "
        "VALUES ('checker', 'closed', 'obsolete', 'proved gone at abc123') "
        "RETURNING id"
    )
    assert rid is not None


async def test_002_adds_the_three_lifecycle_columns(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    columns = {
        row["column_name"]
        for row in await selfheal_pool.fetch(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'repairs'"
        )
    }
    assert {"result_summary", "close_label", "close_reason"} <= columns


async def test_unlaunchable_open_row_is_refused(selfheal_pool: asyncpg.Pool) -> None:
    """S1: the DB itself refuses run-3's failure shape (design §1.4)."""
    await run_selfheal_migrations(selfheal_pool)
    with pytest.raises(asyncpg.CheckViolationError):
        await selfheal_pool.execute(
            "INSERT INTO repairs (found_by, status, red_evidence) "
            "VALUES ('checker', 'open', 'e')"
        )


async def test_closed_row_without_a_reason_is_refused(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    with pytest.raises(asyncpg.CheckViolationError):
        await selfheal_pool.execute(
            "INSERT INTO repairs (found_by, status, close_label) "
            "VALUES ('checker', 'closed', 'obsolete')"
        )


async def test_closed_row_with_an_unknown_label_is_refused(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    with pytest.raises(asyncpg.CheckViolationError):
        await selfheal_pool.execute(
            "INSERT INTO repairs (found_by, status, close_label, close_reason) "
            "VALUES ('checker', 'closed', 'because-i-said-so', 'why')"
        )


async def test_open_row_with_a_null_probe_is_refused(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """NULL passes a bare CHECK (three-valued logic) — 004 refuses it."""
    await run_selfheal_migrations(selfheal_pool)
    art_id = await selfheal_pool.fetchval(
        "INSERT INTO artifacts (path, world, kind) "
        "VALUES ('probe-hole.md', 'dev', 'rule') RETURNING id"
    )
    with pytest.raises(asyncpg.CheckViolationError):
        await selfheal_pool.execute(
            "INSERT INTO repairs (found_by, status, red_evidence, action, "
            "artifact_id, probe) VALUES ('checker', 'open', 'e', 'fix it', $1, NULL)",
            art_id,
        )


async def test_closed_row_with_a_null_label_is_refused(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """A reasoned close still needs its label — NULL must not slip through."""
    await run_selfheal_migrations(selfheal_pool)
    with pytest.raises(asyncpg.CheckViolationError):
        await selfheal_pool.execute(
            "INSERT INTO repairs (found_by, status, close_reason) "
            "VALUES ('checker', 'closed', 'a reason without a label')"
        )


async def test_owner_reviewed_is_no_longer_a_status(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    with pytest.raises(asyncpg.CheckViolationError):
        await selfheal_pool.execute(
            "INSERT INTO repairs (found_by, status) "
            "VALUES ('checker', 'owner_reviewed')"
        )


async def test_migration_007_adds_heartbeat_columns_and_widens_the_checks(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """The janitor's two columns plus the deferred/env closed sets (§4.11)."""
    await run_selfheal_migrations(selfheal_pool)
    cols = {
        row["column_name"]
        for row in await selfheal_pool.fetch(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'runs'"
        )
    }
    assert {"heartbeat_at", "pid"} <= cols
    run_id = await selfheal_pool.fetchval(
        "INSERT INTO runs (run_type, triggered_by, status) "
        "VALUES ('manual', 'test', 'deferred') RETURNING id"
    )
    assert run_id is not None
    await selfheal_pool.execute(
        "UPDATE runs SET limit_hit = 'env' WHERE id = $1", run_id
    )


async def test_003_normalizes_a_pre_existing_owner_reviewed_row(
    selfheal_pool: asyncpg.Pool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """003 is safe on a restored dump that never saw the f5a re-sort pass."""
    real_dir = Path(migrate_mod.__file__).parent / "migrations"
    staged = tmp_path / "migrations"
    staged.mkdir()
    for name in ("001_init.sql", "002_f5a_expand.sql"):
        (staged / name).write_text((real_dir / name).read_text(), encoding="utf-8")
    monkeypatch.setattr(migrate_mod, "_MIGRATIONS_DIR", staged)

    assert await run_selfheal_migrations(selfheal_pool) == 2
    rid = await selfheal_pool.fetchval(
        "INSERT INTO repairs (found_by, status, red_evidence) "
        "VALUES ('checker', 'owner_reviewed', 'consumed by a retro') RETURNING id"
    )
    # A pre-f5a `fixed` row whose fixer summary still sits in `action`.
    fixed_id = await selfheal_pool.fetchval(
        "INSERT INTO repairs (found_by, status, action) "
        "VALUES ('checker', 'fixed', 'I did Y') RETURNING id"
    )

    (staged / "003_f5a_contract.sql").write_text(
        (real_dir / "003_f5a_contract.sql").read_text(), encoding="utf-8"
    )
    assert await run_selfheal_migrations(selfheal_pool) == 1

    row = await selfheal_pool.fetchrow(
        "SELECT status, close_label, close_reason FROM repairs WHERE id = $1", rid
    )
    assert row is not None
    assert row["status"] == "closed"
    assert row["close_label"] == "obsolete"
    assert row["close_reason"]

    moved = await selfheal_pool.fetchrow(
        "SELECT action, result_summary FROM repairs WHERE id = $1", fixed_id
    )
    assert moved is not None
    assert moved["action"] is None
    assert moved["result_summary"] == "I did Y"


async def test_the_rebuilt_check_constraints_still_reject_garbage(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """Migration 007 REBUILDS the two CHECKs (drop + add) — prove the add
    half landed: a widened set that silently became "no constraint" would
    accept anything (post-work test review)."""
    await run_selfheal_migrations(selfheal_pool)
    run_id = await selfheal_pool.fetchval(
        "INSERT INTO runs (run_type, triggered_by) "
        "VALUES ('saturday', 'timer') RETURNING id"
    )
    with pytest.raises(asyncpg.CheckViolationError):
        await selfheal_pool.execute(
            "UPDATE runs SET status = 'garbage' WHERE id = $1", run_id
        )
    with pytest.raises(asyncpg.CheckViolationError):
        await selfheal_pool.execute(
            "UPDATE runs SET limit_hit = 'garbage' WHERE id = $1", run_id
        )
