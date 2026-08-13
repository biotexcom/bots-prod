from __future__ import annotations

import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import asyncpg
import pytest_asyncio

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.retro import (
    breaker_leg_b,
    demote_veto_patterns,
    expire_stale_rows,
    revert_landed,
    stamp_outcomes,
)
from tooling.selfheal.store import SelfhealStore

NOW = datetime(2026, 7, 22, tzinfo=UTC)


@pytest_asyncio.fixture
async def store(selfheal_pool: asyncpg.Pool) -> SelfhealStore:
    await run_selfheal_migrations(selfheal_pool)
    return SelfhealStore(selfheal_pool)


async def _repair(
    pool: asyncpg.Pool,
    *,
    status: str = "fixed",
    repair_class: str = "rule_text_stale",
    artifact_id: int | None = None,
    updated_at: datetime = NOW - timedelta(days=31),
    found_at: datetime | None = None,
    outcome: str | None = None,
) -> int:
    repair_id: int = await pool.fetchval(
        "INSERT INTO repairs (artifact_id, found_by, repair_class, red_evidence, "
        "status, outcome, updated_at, found_at, action, probe) "
        "VALUES ($1, 'checker', $2, 'evidence', $3, $4, $5, $6, "
        "'fix the thing', 'cmd: true') RETURNING id",
        artifact_id,
        repair_class,
        status,
        outcome,
        updated_at,
        found_at or updated_at,
    )
    return repair_id


async def _artifact(pool: asyncpg.Pool, path: str) -> int:
    artifact_id: int = await pool.fetchval(
        "INSERT INTO artifacts (path, world, kind) VALUES ($1, 'dev', 'rule') "
        "RETURNING id",
        path,
    )
    return artifact_id


def _git_repo(tmp_path: Path, *messages: str) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=repo, check=True)
    for index, message in enumerate(messages):
        (repo / f"f{index}.txt").write_text("x")
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-qm", message], cwd=repo, check=True)
    return repo


def test_revert_landed_finds_a_revert_commit(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path, 'Revert "fix(selfheal repair 7): x"')

    assert revert_landed(repo, 7) is True


def test_revert_landed_is_false_without_one(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path, "fix(selfheal repair 7): x")

    assert revert_landed(repo, 7) is False


def test_revert_landed_does_not_confuse_repair_ids(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path, 'Revert "fix(selfheal repair 71): x"')

    assert revert_landed(repo, 7) is False


def test_revert_landed_is_false_outside_a_repo(tmp_path: Path) -> None:
    assert revert_landed(tmp_path, 7) is False


async def test_a_quiet_month_stamps_holding(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    repair_id = await _repair(selfheal_pool, updated_at=NOW - timedelta(days=31))
    repo = _git_repo(tmp_path, "unrelated commit")

    summary = await stamp_outcomes(selfheal_pool, store, repo_root=repo, now=NOW)

    assert summary.holding == 1
    assert summary.recurred == 0
    outcome = await selfheal_pool.fetchval(
        "SELECT outcome FROM repairs WHERE id = $1", repair_id
    )
    assert outcome == "holding"


async def test_exactly_thirty_days_is_already_holding(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    # The boundary itself: >= means day 30 stamps, not day 31.
    repair_id = await _repair(selfheal_pool, updated_at=NOW - timedelta(days=30))
    repo = _git_repo(tmp_path, "unrelated commit")

    summary = await stamp_outcomes(selfheal_pool, store, repo_root=repo, now=NOW)

    assert summary.holding == 1
    outcome = await selfheal_pool.fetchval(
        "SELECT outcome FROM repairs WHERE id = $1", repair_id
    )
    assert outcome == "holding"


async def test_a_young_fix_is_left_alone(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    repair_id = await _repair(selfheal_pool, updated_at=NOW - timedelta(days=5))
    repo = _git_repo(tmp_path, "unrelated commit")

    summary = await stamp_outcomes(selfheal_pool, store, repo_root=repo, now=NOW)

    assert summary.holding == 0
    outcome = await selfheal_pool.fetchval(
        "SELECT outcome FROM repairs WHERE id = $1", repair_id
    )
    assert outcome is None


async def test_a_reverted_fix_is_recurred(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    repair_id = await _repair(selfheal_pool, updated_at=NOW - timedelta(days=31))
    repo = _git_repo(tmp_path, f'Revert "fix(selfheal repair {repair_id}): x"')

    summary = await stamp_outcomes(selfheal_pool, store, repo_root=repo, now=NOW)

    assert summary.recurred == 1
    assert summary.holding == 0
    outcome = await selfheal_pool.fetchval(
        "SELECT outcome FROM repairs WHERE id = $1", repair_id
    )
    assert outcome == "recurred"


async def test_a_newer_row_on_the_same_artifact_and_class_is_recurred(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    artifact_id = await _artifact(selfheal_pool, ".claude/rules/a.md")
    # young enough that the 30-day rule alone would leave it untouched
    repair_id = await _repair(
        selfheal_pool, artifact_id=artifact_id, updated_at=NOW - timedelta(days=5)
    )
    await _repair(
        selfheal_pool,
        status="open",
        artifact_id=artifact_id,
        updated_at=NOW - timedelta(days=1),
        found_at=NOW - timedelta(days=1),
    )
    repo = _git_repo(tmp_path, "unrelated commit")

    summary = await stamp_outcomes(selfheal_pool, store, repo_root=repo, now=NOW)

    assert summary.recurred == 1
    outcome = await selfheal_pool.fetchval(
        "SELECT outcome FROM repairs WHERE id = $1", repair_id
    )
    assert outcome == "recurred"


async def test_a_newer_row_of_a_different_class_is_not_a_recurrence(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    artifact_id = await _artifact(selfheal_pool, ".claude/rules/a.md")
    await _repair(
        selfheal_pool, artifact_id=artifact_id, updated_at=NOW - timedelta(days=5)
    )
    await _repair(
        selfheal_pool,
        status="open",
        repair_class="something_else",
        artifact_id=artifact_id,
        found_at=NOW - timedelta(days=1),
    )
    repo = _git_repo(tmp_path, "unrelated commit")

    summary = await stamp_outcomes(selfheal_pool, store, repo_root=repo, now=NOW)

    assert summary.recurred == 0
    assert summary.holding == 0


async def test_already_stamped_rows_are_not_restamped(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    await _repair(selfheal_pool, updated_at=NOW - timedelta(days=31), outcome="holding")
    repo = _git_repo(tmp_path, "unrelated commit")

    summary = await stamp_outcomes(selfheal_pool, store, repo_root=repo, now=NOW)

    assert summary.holding == 0
    assert summary.recurred == 0


async def test_veto_demotion_fires_at_two_reverted_rows(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    first = await _repair(selfheal_pool, status="reverted", repair_class="noisy_class")
    second = await _repair(selfheal_pool, status="reverted", repair_class="noisy_class")

    demoted = await demote_veto_patterns(selfheal_pool, store)

    assert demoted == ("noisy_class",)
    row = await selfheal_pool.fetchrow(
        "SELECT repair_class, status, red_evidence FROM repairs "
        "WHERE meta ->> 'seed_key' = 'veto-demote-noisy_class'"
    )
    assert row is not None
    assert row["repair_class"] == "rule_demotion_proposal"
    assert row["status"] == "proposal"
    assert str(first) in row["red_evidence"]
    assert str(second) in row["red_evidence"]
    # the row must say out loud that only the owner can act on it
    assert "owner" in row["red_evidence"].lower()


async def test_veto_demotion_is_silent_at_one_reverted_row(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await _repair(selfheal_pool, status="reverted", repair_class="noisy_class")

    assert await demote_veto_patterns(selfheal_pool, store) == ()
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 1


async def test_veto_demotion_is_idempotent(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await _repair(selfheal_pool, status="reverted", repair_class="noisy_class")
    await _repair(selfheal_pool, status="reverted", repair_class="noisy_class")

    await demote_veto_patterns(selfheal_pool, store)
    second = await demote_veto_patterns(selfheal_pool, store)

    assert second == ()
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 3


async def test_veto_demotion_never_counts_its_own_proposals(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    # a demotion proposal is not itself a reverted repair — it must not feed back
    await _repair(
        selfheal_pool, status="reverted", repair_class="rule_demotion_proposal"
    )
    await _repair(
        selfheal_pool, status="reverted", repair_class="rule_demotion_proposal"
    )

    demoted = await demote_veto_patterns(selfheal_pool, store)

    assert demoted == ()


async def test_idle_proposal_is_closed_obsolete(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """A proposal nobody hit again for 90 days ages out, with its reason."""
    repair_id = await _repair(
        selfheal_pool, status="proposal", updated_at=NOW - timedelta(days=91)
    )

    summary = await expire_stale_rows(selfheal_pool, store, now=NOW)

    assert summary.obsoleted == 1
    row = await selfheal_pool.fetchrow(
        "SELECT status, close_label, close_reason FROM repairs WHERE id = $1",
        repair_id,
    )
    assert row is not None
    assert (row["status"], row["close_label"]) == ("closed", "obsolete")
    assert "90d" in row["close_reason"]


async def test_fresh_proposal_survives(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    repair_id = await _repair(
        selfheal_pool, status="proposal", updated_at=NOW - timedelta(days=10)
    )

    summary = await expire_stale_rows(selfheal_pool, store, now=NOW)

    assert summary.obsoleted == 0
    status = await selfheal_pool.fetchval(
        "SELECT status FROM repairs WHERE id = $1", repair_id
    )
    assert status == "proposal"


async def test_unclaimed_waiting_is_closed_rejected(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    repair_id = await _repair(
        selfheal_pool, status="waiting", updated_at=NOW - timedelta(days=91)
    )

    summary = await expire_stale_rows(selfheal_pool, store, now=NOW)

    assert summary.rejected == 1
    row = await selfheal_pool.fetchrow(
        "SELECT status, close_label, close_reason FROM repairs WHERE id = $1",
        repair_id,
    )
    assert row is not None
    assert (row["status"], row["close_label"]) == ("closed", "rejected")
    assert "re-found" in row["close_reason"]


async def test_recently_touched_waiting_survives(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    repair_id = await _repair(
        selfheal_pool, status="waiting", updated_at=NOW - timedelta(days=30)
    )

    summary = await expire_stale_rows(selfheal_pool, store, now=NOW)

    assert summary.rejected == 0
    status = await selfheal_pool.fetchval(
        "SELECT status FROM repairs WHERE id = $1", repair_id
    )
    assert status == "waiting"


async def test_breaker_leg_b_counts_reverts_and_real_recurrences(
    selfheal_pool: asyncpg.Pool, store: SelfhealStore
) -> None:
    reverted = await _repair(
        selfheal_pool, status="reverted", updated_at=NOW - timedelta(days=1)
    )
    recurred = await _repair(
        selfheal_pool,
        status="fixed",
        repair_class="wording",
        outcome="recurred",
        updated_at=NOW - timedelta(days=2),
    )

    count, ids = await breaker_leg_b(selfheal_pool, now=NOW)

    assert count == 2
    assert sorted(ids) == sorted([reverted, recurred])


async def test_breaker_leg_b_carves_out_fact_rot_and_drift_recurrences(
    selfheal_pool: asyncpg.Pool, store: SelfhealStore
) -> None:
    """28 `recurred` stamps landed in one week and NONE was a quality failure.

    27 were `skill_content_stale` (the world moved — the owner's fact-rot
    ruling) and the drift class's recurrence signal is structurally unreliable
    in both directions (§4.8).
    """
    for repair_class in ("skill_content_stale", "rot_ttl_expired", "rot_symbol_drift"):
        await _repair(
            selfheal_pool,
            status="fixed",
            repair_class=repair_class,
            outcome="recurred",
            updated_at=NOW - timedelta(days=1),
        )

    count, ids = await breaker_leg_b(selfheal_pool, now=NOW)

    assert (count, ids) == (0, ())


async def test_breaker_leg_b_ignores_rows_outside_the_window(
    selfheal_pool: asyncpg.Pool, store: SelfhealStore
) -> None:
    await _repair(selfheal_pool, status="reverted", updated_at=NOW - timedelta(days=8))

    assert await breaker_leg_b(selfheal_pool, now=NOW) == (0, ())


async def test_breaker_leg_b_window_boundary_is_exclusive_at_seven_days(
    selfheal_pool: asyncpg.Pool, store: SelfhealStore
) -> None:
    # The SQL is a strict `>`: exactly-7-days-old is OUT, a minute newer is
    # IN (post-work test review: an `>=` slip at the cutoff had no pin).
    await _repair(selfheal_pool, status="reverted", updated_at=NOW - timedelta(days=7))
    inside = await _repair(
        selfheal_pool,
        status="reverted",
        updated_at=NOW - timedelta(days=7) + timedelta(minutes=1),
    )

    count, ids = await breaker_leg_b(selfheal_pool, now=NOW)

    assert (count, ids) == (1, (inside,))


async def test_breaker_leg_b_always_counts_a_revert_whatever_its_class(
    selfheal_pool: asyncpg.Pool, store: SelfhealStore
) -> None:
    """The carve-out is recurrence-only: a REVERT is a quality failure."""
    reverted = await _repair(
        selfheal_pool,
        status="reverted",
        repair_class="skill_content_stale",
        updated_at=NOW - timedelta(days=1),
    )

    assert await breaker_leg_b(selfheal_pool, now=NOW) == (1, (reverted,))


def test_a_clustering_label_is_never_a_recurrence_signal() -> None:
    """Run 80 closed the doors on `retro_cluster` — a PROVENANCE label, not a
    defect class: it means «the retro merged several findings into this row».

    `_RECURRENCE` matches artifact + class, so ANY second cluster ever written
    against the same artifact stamps the older one `recurred`, whatever the two
    were about. Repairs 258 (process.md) and 733 (harden-skill) were stamped
    exactly so, by tonight's own new clusters 973 and 901 on those same files,
    and two thirds of the trip was that arithmetic. The reasoning is the one
    already written for `rot_symbol_drift`: a class that says nothing about the
    defect cannot say the defect came back. Reverts still count — always.
    """
    from tooling.selfheal.retro import RECURRENCE_UNRELIABLE_CLASSES

    assert "retro_cluster" in RECURRENCE_UNRELIABLE_CLASSES
