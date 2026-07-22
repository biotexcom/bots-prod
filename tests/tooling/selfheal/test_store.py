from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import asyncpg
import pytest_asyncio

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.model import FoundBy, Kind, RepairStatus, World
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore


@pytest_asyncio.fixture
async def store(selfheal_pool: asyncpg.Pool) -> AsyncIterator[SelfhealStore]:
    await run_selfheal_migrations(selfheal_pool)
    yield SelfhealStore(selfheal_pool)


def _artifact(
    path: str, *, verified_version: str | None = None, subject: str | None = None
) -> ArtifactSeed:
    return ArtifactSeed(
        path=path,
        world=World.DEV,
        kind=Kind.RULE,
        verified_version=verified_version,
        subject=subject,
    )


def _repair(
    seed_key: str,
    *,
    artifact_path: str | None = None,
    red_evidence: str = "evidence long enough to be self-contained " * 2,
    meta: dict[str, object] | None = None,
) -> RepairSeed:
    return RepairSeed(
        seed_key=seed_key,
        found_by=FoundBy.CHECKER,
        repair_class="rule_text_stale",
        red_evidence=red_evidence,
        status=RepairStatus.OPEN,
        artifact_path=artifact_path,
        meta=meta or {},
    )


async def test_upsert_artifact_inserts_then_updates(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    first = await store.upsert_artifact(
        _artifact(".claude/rules/a.md", verified_version="v1")
    )
    second = await store.upsert_artifact(
        _artifact(".claude/rules/a.md", verified_version="v2")
    )

    assert first == second
    rows = await selfheal_pool.fetch(
        "SELECT verified_version FROM artifacts WHERE invalid_at IS NULL"
    )
    assert [r["verified_version"] for r in rows] == ["v2"]


async def test_upsert_preserves_usage_counters(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.upsert_artifact(_artifact(".claude/rules/b.md"))
    await selfheal_pool.execute("UPDATE artifacts SET invocations = 5")

    await store.upsert_artifact(_artifact(".claude/rules/b.md", subject="x"))

    assert await selfheal_pool.fetchval("SELECT invocations FROM artifacts") == 5


async def test_insert_repair_seed_is_idempotent(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    first = await store.insert_repair_seed(_repair("k-dup"))
    second = await store.insert_repair_seed(_repair("k-dup"))

    assert first is not None
    assert second is None
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 1


async def test_repair_seed_resolves_artifact_path(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    artifact_id = await store.upsert_artifact(_artifact(".claude/rules/c.md"))

    await store.insert_repair_seed(
        _repair("k-linked", artifact_path=".claude/rules/c.md")
    )
    await store.insert_repair_seed(_repair("k-orphan", artifact_path="nope.md"))

    linked = await selfheal_pool.fetchrow(
        "SELECT artifact_id FROM repairs WHERE meta ->> 'seed_key' = 'k-linked'"
    )
    orphan = await selfheal_pool.fetchrow(
        "SELECT artifact_id, meta FROM repairs WHERE meta ->> 'seed_key' = 'k-orphan'"
    )
    assert linked is not None and linked["artifact_id"] == artifact_id
    assert orphan is not None and orphan["artifact_id"] is None
    assert orphan["meta"]["unresolved_path"] == "nope.md"


async def test_text_passes_choke_point(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.insert_repair_seed(
        _repair("k-dirty", red_evidence="x​call +998901234567")
    )

    stored = await selfheal_pool.fetchval(
        "SELECT red_evidence FROM repairs WHERE meta ->> 'seed_key' = 'k-dirty'"
    )
    assert "​" not in stored
    assert "[PHONE]" in stored


async def test_state_roundtrip_and_upsert(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.set_state("doors", "closed", reason="construction", changed_by="f1")
    assert await store.get_state("doors") == "closed"

    await store.set_state("doors", "open", reason="trial done", changed_by="owner")

    assert await store.get_state("doors") == "open"
    assert await selfheal_pool.fetchval("SELECT reason FROM state") == "trial done"
    assert await store.get_state("missing") is None


async def test_metrics_insert_and_delete_by_source(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.insert_metric(
        scope="session",
        name="stage_output_tokens",
        value=120,
        recorded_at=datetime(2026, 7, 21, tzinfo=UTC),
        meta={"source": "backfill", "session_id": "s1"},
    )

    assert await selfheal_pool.fetchval("SELECT count(*) FROM metrics") == 1
    assert await store.delete_metrics_by_source("backfill") == 1
    assert await selfheal_pool.fetchval("SELECT count(*) FROM metrics") == 0


async def test_stamp_outcome_sets_holding(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    repair_id = await store.insert_repair_seed(_repair("t1-outcome"))
    assert repair_id is not None

    await store.stamp_outcome(repair_id, "holding")

    row = await selfheal_pool.fetchrow(
        "SELECT outcome FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None and row["outcome"] == "holding"


async def test_merge_repair_meta_preserves_existing_keys(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    repair_id = await store.insert_repair_seed(_repair("t1-merge"))
    assert repair_id is not None

    await store.merge_repair_meta(repair_id, {"fixer_session_id": "s1"})

    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert meta["seed_key"] == "t1-merge"
    assert meta["fixer_session_id"] == "s1"


async def test_merge_run_meta_preserves_existing_keys(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    await store.merge_run_meta(run_id, {"retro_session_id": "s1"})
    await store.merge_run_meta(run_id, {"checkup_session_id": "s2"})

    meta = await selfheal_pool.fetchval("SELECT meta FROM runs WHERE id = $1", run_id)
    assert meta == {"retro_session_id": "s1", "checkup_session_id": "s2"}


async def test_touch_artifact_usage_increments(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.upsert_artifact(_artifact(".claude/rules/usage.md"))
    newer = datetime(2026, 7, 21, tzinfo=UTC)
    older = datetime(2026, 7, 14, tzinfo=UTC)

    await store.touch_artifact_usage(
        ".claude/rules/usage.md", invocations_add=2, last_used_at=newer
    )
    await store.touch_artifact_usage(
        ".claude/rules/usage.md", invocations_add=3, last_used_at=older
    )

    row = await selfheal_pool.fetchrow(
        "SELECT invocations, last_used_at FROM artifacts WHERE path = $1",
        ".claude/rules/usage.md",
    )
    assert row is not None
    assert row["invocations"] == 5
    # GREATEST keeps the newest touch — an out-of-order mine never rewinds it.
    assert row["last_used_at"] == newer


async def test_touch_artifact_usage_ignores_unknown_path(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.touch_artifact_usage(
        "nope.md", invocations_add=1, last_used_at=datetime(2026, 7, 21, tzinfo=UTC)
    )

    assert await selfheal_pool.fetchval("SELECT count(*) FROM artifacts") == 0


async def test_record_package_update_row(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    update_id = await store.record_package_update(
        package="package:superpowers",
        from_version="6.1.0",
        to_version="6.1.1",
        from_sha="aaa",
        to_sha="bbb",
        verified_by="claude plugin validate --strict",
        outcome="held",
        run_id=run_id,
        meta={"scope": "user"},
    )

    row = await selfheal_pool.fetchrow(
        "SELECT * FROM package_updates WHERE id = $1", update_id
    )
    assert row is not None
    assert row["package"] == "package:superpowers"
    assert row["from_version"] == "6.1.0"
    assert row["to_version"] == "6.1.1"
    assert row["outcome"] == "held"
    assert row["run_id"] == run_id
    assert row["meta"] == {"scope": "user"}


async def test_meta_string_values_pass_choke_point(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    # meta is sanitized one level deep (the documented seed contract) — pin it.
    await store.insert_repair_seed(
        _repair("k-meta-dirty", meta={"target": "call +998901234567 now"})
    )

    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM repairs WHERE meta ->> 'seed_key' = 'k-meta-dirty'"
    )
    assert meta["target"] == "call [PHONE] now"
