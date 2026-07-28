from __future__ import annotations

from collections import Counter
from pathlib import Path

import asyncpg

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.seed_estate import seed_estate
from tooling.selfheal.seed_repairs import SEED_REPAIRS, seed_repairs

_PARKED_KEYS = (
    "retro18-p13-brain-skill-trigger",
    "retro18-p14-right-size-testing",
    "retro18-p15-first-pass-clean",
)


def test_seed_data_shape() -> None:
    keys = [seed.seed_key for seed in SEED_REPAIRS]

    assert len(SEED_REPAIRS) == 28
    assert len(set(keys)) == 28
    assert Counter(seed.status for seed in SEED_REPAIRS) == {
        RepairStatus.PROPOSAL: 25,
        RepairStatus.WAITING: 3,
    }
    assert all(len(seed.red_evidence) >= 60 for seed in SEED_REPAIRS)
    # Historical observations are not launchable work: the seeder never mints
    # an `open` row (design §4.2; migration 003 would refuse them anyway).
    assert not [s for s in SEED_REPAIRS if s.status is RepairStatus.OPEN]


def test_parked_rows_are_covered_by_construction() -> None:
    parked = [s for s in SEED_REPAIRS if s.seed_key in _PARKED_KEYS]

    assert len(parked) == 3
    for seed in parked:
        assert seed.status is RepairStatus.WAITING
        assert seed.found_by is FoundBy.OWNER
        assert str(seed.meta["covered_by"]).strip()


async def test_seed_repairs_idempotent(
    tmp_path: Path, selfheal_pool: asyncpg.Pool
) -> None:
    repo = Path.cwd()
    await run_selfheal_migrations(selfheal_pool)
    await seed_estate(selfheal_pool, repo_root=repo, home=tmp_path / "nohome")

    first = await seed_repairs(selfheal_pool)
    second = await seed_repairs(selfheal_pool)

    assert first == 28
    assert second == 0
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 28
    linked = await selfheal_pool.fetchval(
        "SELECT artifact_id FROM repairs "
        "WHERE meta ->> 'seed_key' = 'k-handlers-fsm-strategy'"
    )
    assert linked is not None


def test_every_seed_artifact_path_resolves_in_estate() -> None:
    # A rename/deletion of a referenced estate file would silently orphan the
    # repair row (unresolved_path in meta) — pin the reference set instead.
    from tooling.selfheal.seed_estate import enumerate_estate

    estate_paths = {
        seed.path for seed in enumerate_estate(Path.cwd(), home=Path.home())
    }
    referenced = [
        seed.artifact_path for seed in SEED_REPAIRS if seed.artifact_path is not None
    ]

    assert referenced, "non-vacuity: at least one seed carries an artifact_path"
    missing = [p for p in referenced if p not in estate_paths]
    assert missing == [], f"seed artifact_path not in the estate registry: {missing}"
