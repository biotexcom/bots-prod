"""The f6 backfill: 43 parked findings become launchable work, one row per skill.

Per SKILL, not per finding: two rows on one artifact can never run in
parallel (the lease), so 43 rows would be strictly slower AND ~$45 instead of
~$13. The biggest cluster is 18 findings in ONE file, all the same mechanical
edit.
"""

from __future__ import annotations

import asyncpg

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.model import FoundBy, Kind, Provenance, RepairStatus, World
from tooling.selfheal.seed_passport_findings import cluster_parked_findings
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore

_SKILL_A = "/root/.claude/skills/docker-patterns"
_SKILL_B = "/root/.claude/skills/redis-patterns"


async def _seed_proposal(
    store: SelfhealStore,
    path: str,
    *,
    key: str,
    evidence: str,
    meta: dict[str, object] | None = None,
) -> int:
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key=key,
            found_by=FoundBy.CHECKER,
            repair_class="skill_content_stale",
            red_evidence=evidence,
            status=RepairStatus.PROPOSAL,
            provenance=Provenance.THIRD_PARTY_TEXT,
            artifact_path=path,
            meta=meta if meta is not None else {"phase": "f6"},
        )
    )
    assert repair_id is not None
    return repair_id


async def _setup(pool: asyncpg.Pool) -> SelfhealStore:
    await run_selfheal_migrations(pool)
    store = SelfhealStore(pool)
    for path in (_SKILL_A, _SKILL_B):
        await store.upsert_artifact(
            ArtifactSeed(path=path, world=World.DEV, kind=Kind.SKILL)
        )
    return store


async def test_clusters_one_row_per_skill_and_closes_the_members(
    selfheal_pool: asyncpg.Pool,
) -> None:
    store = await _setup(selfheal_pool)
    a1 = await _seed_proposal(
        store, _SKILL_A, key="a1", evidence="compose.md:10 claims postgres 13"
    )
    a2 = await _seed_proposal(
        store, _SKILL_A, key="a2", evidence="compose.md:22 claims redis 6"
    )
    b1 = await _seed_proposal(
        store, _SKILL_B, key="b1", evidence="SKILL.md:5 claims redis-py 4"
    )

    report = await cluster_parked_findings(selfheal_pool, store, apply=True)

    assert {r.path: r.members for r in report.clusters} == {
        _SKILL_A: 2,
        _SKILL_B: 1,
    }
    for member in (a1, a2, b1):
        row = await selfheal_pool.fetchrow(
            "SELECT status, close_label, close_reason FROM repairs WHERE id = $1",
            member,
        )
        assert row is not None
        assert row["status"] == "closed"
        assert row["close_label"] == "became_task"
        assert "clustered into repair" in row["close_reason"]
    new_rows = await selfheal_pool.fetch(
        "SELECT a.path, r.status, r.action, r.probe, r.provenance, r.meta "
        "FROM repairs r JOIN artifacts a ON a.id = r.artifact_id "
        "WHERE r.status = 'open' ORDER BY a.path"
    )
    assert [r["path"] for r in new_rows] == [_SKILL_A, _SKILL_B]
    first = new_rows[0]
    assert first["provenance"] == "third_party_text"
    assert first["probe"].startswith("text: ")
    # every member's evidence rides the work order — nothing is summarised away
    assert "compose.md:10 claims postgres 13" in first["action"]
    assert "compose.md:22 claims redis 6" in first["action"]
    assert sorted(first["meta"]["clustered_from"]) == sorted([a1, a2])


async def test_a_record_only_row_without_the_f6_phase_key_is_left_alone(
    selfheal_pool: asyncpg.Pool,
) -> None:
    # Rows 516/517 are RECORDS of already-done hand repairs, not work. The
    # `meta.phase='f6'` selector is what excludes exactly those two.
    store = await _setup(selfheal_pool)
    record = await _seed_proposal(
        store,
        _SKILL_A,
        key="record",
        evidence="already fixed by hand",
        meta={"trigger": "doc-miss"},
    )

    report = await cluster_parked_findings(selfheal_pool, store, apply=True)

    assert report.clusters == ()
    row = await selfheal_pool.fetchrow(
        "SELECT status FROM repairs WHERE id = $1", record
    )
    assert row is not None
    assert row["status"] == "proposal"


async def test_a_dry_run_writes_nothing(selfheal_pool: asyncpg.Pool) -> None:
    store = await _setup(selfheal_pool)
    member = await _seed_proposal(
        store, _SKILL_A, key="a1", evidence="compose.md:10 claims postgres 13"
    )

    report = await cluster_parked_findings(selfheal_pool, store, apply=False)

    assert [r.members for r in report.clusters] == [1]
    row = await selfheal_pool.fetchrow(
        "SELECT status FROM repairs WHERE id = $1", member
    )
    assert row is not None
    assert row["status"] == "proposal"
    assert (
        await selfheal_pool.fetchval(
            "SELECT count(*) FROM repairs WHERE status = 'open'"
        )
        == 0
    )


async def test_rerunning_changes_nothing(selfheal_pool: asyncpg.Pool) -> None:
    store = await _setup(selfheal_pool)
    await _seed_proposal(
        store, _SKILL_A, key="a1", evidence="compose.md:10 claims postgres 13"
    )

    first = await cluster_parked_findings(selfheal_pool, store, apply=True)
    second = await cluster_parked_findings(selfheal_pool, store, apply=True)

    assert first.clusters and second.clusters == ()
    assert (
        await selfheal_pool.fetchval(
            "SELECT count(*) FROM repairs WHERE status = 'open'"
        )
        == 1
    )


async def test_a_skill_whose_rows_were_already_closed_drops_out(
    selfheal_pool: asyncpg.Pool,
) -> None:
    # A parallel live session may have hand-fixed and closed a skill's rows;
    # they simply never get clustered.
    store = await _setup(selfheal_pool)
    member = await _seed_proposal(
        store, _SKILL_A, key="a1", evidence="compose.md:10 claims postgres 13"
    )
    await selfheal_pool.execute(
        "UPDATE repairs SET status = 'closed', close_label = 'obsolete', "
        "close_reason = 'hand-fixed' WHERE id = $1",
        member,
    )

    report = await cluster_parked_findings(selfheal_pool, store, apply=True)

    assert report.clusters == ()
