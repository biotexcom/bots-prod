from __future__ import annotations

import asyncpg
import pytest

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.journal import TRIGGERS, build_seed, journal
from tooling.selfheal.model import FoundBy, Provenance, RepairStatus


def test_build_seed_shapes_proposal_row() -> None:
    seed = build_seed(
        trigger="rule-gap",
        evidence="X had no rule",
        artifact=".claude/rules/x.md",
        repair_class=None,
    )

    assert seed.status is RepairStatus.PROPOSAL
    assert seed.found_by is FoundBy.SELF_REVIEW
    assert seed.provenance is Provenance.OWN_SESSION
    assert seed.repair_class == "rule-gap"
    assert seed.artifact_path == ".claude/rules/x.md"
    assert seed.red_evidence == "X had no rule"
    assert seed.seed_key.startswith("obs-")


def test_build_seed_class_overrides_the_trigger() -> None:
    seed = build_seed(
        trigger="rule-gap", evidence="e", artifact=None, repair_class="rule_text_stale"
    )

    assert seed.repair_class == "rule_text_stale"
    assert seed.meta["trigger"] == "rule-gap"


def test_seed_key_is_stable_per_trigger_and_evidence() -> None:
    same = build_seed(
        trigger="doc-miss", evidence="e", artifact=None, repair_class=None
    )
    again = build_seed(
        trigger="doc-miss", evidence="e", artifact=None, repair_class=None
    )
    other = build_seed(
        trigger="doc-miss", evidence="different", artifact=None, repair_class=None
    )

    assert same.seed_key == again.seed_key
    assert same.seed_key != other.seed_key


def test_triggers_are_the_nine_accumulator_triggers() -> None:
    assert TRIGGERS == (
        "rule-unclear",
        "rule-gap",
        "rule-conflict",
        "gate-friction",
        "third-repeat",
        "plan-blindspot",
        "owner-correction",
        "doc-miss",
        "out-of-scope-idea",
    )


def test_build_seed_rejects_an_unknown_trigger() -> None:
    with pytest.raises(ValueError, match="unknown trigger"):
        build_seed(
            trigger="not-a-trigger",  # type: ignore[arg-type]
            evidence="e",
            artifact=None,
            repair_class=None,
        )


async def test_journal_is_idempotent(selfheal_pool: asyncpg.Pool) -> None:
    await run_selfheal_migrations(selfheal_pool)
    seed = build_seed(
        trigger="owner-correction",
        evidence="the owner corrected the session",
        artifact=None,
        repair_class=None,
    )

    first = await journal(selfheal_pool, seed)
    second = await journal(selfheal_pool, seed)

    assert first is not None
    assert second is None
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 1


async def test_journal_writes_a_proposal_row_through_the_store(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    seed = build_seed(
        trigger="gate-friction",
        evidence="the gate blocked call +998901234567",
        artifact=None,
        repair_class=None,
    )

    repair_id = await journal(selfheal_pool, seed)

    row = await selfheal_pool.fetchrow(
        "SELECT status, found_by, repair_class, red_evidence FROM repairs "
        "WHERE id = $1",
        repair_id,
    )
    assert row is not None
    assert row["status"] == "proposal"
    assert row["found_by"] == "self_review"
    assert row["repair_class"] == "gate-friction"
    # the store's sanitize choke point still owns every text write
    assert "[PHONE]" in row["red_evidence"]
