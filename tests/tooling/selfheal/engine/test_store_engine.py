"""Engine-side writes on SelfhealStore: runs, verdicts, decoy stamp, probe."""

from __future__ import annotations

import os

import asyncpg

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.model import FoundBy, Kind, RepairStatus, World
from tooling.selfheal.store import (
    ArtifactSeed,
    AttemptResult,
    RepairSeed,
    RunResult,
    SelfhealStore,
)


async def _store(pool: asyncpg.Pool) -> SelfhealStore:
    await run_selfheal_migrations(pool)
    store = SelfhealStore(pool)
    # The queue contract (migration 003) binds an `open` row to a REAL
    # artifact row, so the seeds below need one to point at.
    await store.upsert_artifact(
        ArtifactSeed(path="x.md", world=World.DEV, kind=Kind.RULE)
    )
    return store


async def test_insert_and_finish_run_records_honest_remainder(
    selfheal_pool: asyncpg.Pool,
) -> None:
    store = await _store(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    await store.finish_run(
        run_id,
        RunResult(
            status="completed",
            planned=3,
            done=1,
            skipped=2,
            limit_hit="budget",
            tokens=1234,
            cost_usd=0.5,
            meta={"note": "t"},
        ),
    )
    row = await selfheal_pool.fetchrow("SELECT * FROM runs WHERE id = $1", run_id)
    assert row is not None
    assert row["status"] == "completed"
    assert (row["planned"], row["done"], row["skipped"]) == (3, 1, 2)
    assert row["limit_hit"] == "budget"
    assert row["finished_at"] is not None


async def test_repair_seed_probe_column_and_attempt_result(
    selfheal_pool: asyncpg.Pool,
) -> None:
    store = await _store(selfheal_pool)
    rid = await store.insert_repair_seed(
        RepairSeed(
            seed_key="t-probe-1",
            found_by=FoundBy.CHECKER,
            repair_class="test",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path="x.md",
            probe="cmd: true",
            action="fix the thing",
        )
    )
    assert rid is not None
    probe = await selfheal_pool.fetchval("SELECT probe FROM repairs WHERE id = $1", rid)
    assert probe == "cmd: true"
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    await store.record_attempt_result(
        rid,
        AttemptResult(
            attempts=1,
            status="fixed",
            verdict="green",
            verifier_model="claude-sonnet-5",
            green_tier="fact",
            commit_sha="deadbeef",
            result_summary="stub fix",
            tokens=10,
            cost_usd=0.01,
            run_id=run_id,
            provisional_until_uses=None,
        ),
    )
    row = await selfheal_pool.fetchrow("SELECT * FROM repairs WHERE id = $1", rid)
    assert row is not None
    assert row["status"] == "fixed" and row["verdict"] == "green"
    assert row["run_id"] == run_id and row["attempts"] == 1


async def test_stamp_decoy_merges_meta(selfheal_pool: asyncpg.Pool) -> None:
    store = await _store(selfheal_pool)
    rid = await store.insert_repair_seed(
        RepairSeed(
            seed_key="t-decoy-1",
            found_by=FoundBy.CHECKER,
            repair_class="decoy",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path="x.md",
            probe="text: fake",
            action="fix the thing",
        )
    )
    assert rid is not None
    await store.stamp_decoy(rid)
    row = await selfheal_pool.fetchrow(
        "SELECT meta, status FROM repairs WHERE id = $1", rid
    )
    assert row is not None
    assert row["meta"]["decoy"] is True and row["meta"]["seed_key"] == "t-decoy-1"
    assert row["status"] == "decoy"  # own terminal status, never "reverted"


async def test_finish_run_raises_the_report_flag(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """A run that DID something owes the owner a report (design §4.8)."""
    store = await _store(selfheal_pool)
    run_id = await store.insert_run(run_type="saturday", triggered_by="timer")

    await store.finish_run(
        run_id,
        RunResult(
            status="completed",
            planned=1,
            done=1,
            skipped=0,
            limit_hit=None,
            tokens=10,
            cost_usd=0.1,
            report_pending=True,
        ),
    )

    assert await store.get_state("report_pending_run") == str(run_id)


async def test_finish_run_leaves_the_flag_down_for_an_empty_run(
    selfheal_pool: asyncpg.Pool,
) -> None:
    store = await _store(selfheal_pool)
    run_id = await store.insert_run(run_type="saturday", triggered_by="timer")

    await store.finish_run(
        run_id,
        RunResult(
            status="completed",
            planned=0,
            done=0,
            skipped=0,
            limit_hit=None,
            tokens=0,
            cost_usd=0.0,
        ),
    )

    assert await store.get_state("report_pending_run") is None


async def test_a_run_row_stamps_its_pid_and_heartbeat(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """The janitor reaps by pid; a row without one is unreapable evidence."""
    store = await _store(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    row = await selfheal_pool.fetchrow(
        "SELECT pid, heartbeat_at FROM runs WHERE id = $1", run_id
    )
    assert row is not None
    assert row["pid"] == os.getpid()
    assert row["heartbeat_at"] is not None


async def test_beat_run_moves_the_heartbeat_forward(
    selfheal_pool: asyncpg.Pool,
) -> None:
    store = await _store(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    await selfheal_pool.execute(
        "UPDATE runs SET heartbeat_at = now() - interval '5 minutes' WHERE id = $1",
        run_id,
    )
    before = await selfheal_pool.fetchval(
        "SELECT heartbeat_at FROM runs WHERE id = $1", run_id
    )

    await store.beat_run(run_id)

    after = await selfheal_pool.fetchval(
        "SELECT heartbeat_at FROM runs WHERE id = $1", run_id
    )
    assert after > before
