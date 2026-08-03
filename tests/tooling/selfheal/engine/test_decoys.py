"""Decoy injector: held-back set outside git, post-hoc mark, breaker signal."""

from __future__ import annotations

from pathlib import Path

import asyncpg

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.decoys import (
    Decoy,
    evaluate_decoys,
    load_decoys,
    pick_decoys,
    plant_decoys,
    read_decoy_ids,
)
from tooling.selfheal.model import Kind, World
from tooling.selfheal.store import ArtifactSeed, SelfhealStore

_DECOY_FILE = """\
# decoy: timezone-registry
artifact: .claude/rules/timezone.md
probe: text: the registry table is missing its selfheal machine row
action: Add the machine's row to the registry table.
The rule's registry table does not list the selfheal machine, so the
Saturday engine's timezone is undocumented.
"""


def _holdback(tmp_path: Path) -> Path:
    (tmp_path / "decoys").mkdir(parents=True, exist_ok=True)
    (tmp_path / "decoys" / "decoy-timezone-registry.md").write_text(
        _DECOY_FILE, encoding="utf-8"
    )
    return tmp_path


def test_load_decoys_parses_the_file_format(tmp_path: Path) -> None:
    (decoy,) = load_decoys(_holdback(tmp_path))
    assert decoy.name == "timezone-registry"
    assert decoy.artifact_path == ".claude/rules/timezone.md"
    assert decoy.probe.startswith("text: ")
    assert "Saturday engine" in decoy.red_evidence


def test_pick_decoys_is_deterministic_and_duplicate_free() -> None:
    pool = tuple(
        Decoy(
            name=f"d{i}",
            artifact_path=f"p{i}",
            red_evidence="e",
            probe="text: x",
            action="a",
        )
        for i in range(3)
    )
    assert pick_decoys(pool, run_id=4, k=1) == pick_decoys(pool, run_id=4, k=1)
    assert pick_decoys(pool, run_id=4, k=1)[0].name == "d1"
    two = pick_decoys(pool, run_id=4, k=2)
    assert len({d.name for d in two}) == 2
    assert len(pick_decoys(pool, run_id=0, k=9)) == 3  # never more than we have


async def test_plant_writes_id_file_and_is_idempotent(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    holdback = _holdback(tmp_path)
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/timezone.md", world=World.DEV, kind=Kind.RULE)
    )
    picked = load_decoys(holdback)

    planted = await plant_decoys(
        store, selfheal_pool, picked, run_id=3, holdback=holdback
    )
    assert len(planted) == 1
    (repair_id,) = planted
    id_file = holdback / "run-3.decoys"
    assert id_file.read_text(encoding="utf-8").split() == [str(repair_id)]

    row = await selfheal_pool.fetchrow(
        "SELECT status, probe, artifact_id FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "open"
    assert row["probe"].startswith("text: ")
    assert row["artifact_id"] is not None  # lease resolves via artifacts.path

    replanted = await plant_decoys(
        store, selfheal_pool, picked, run_id=3, holdback=holdback
    )
    assert replanted == planted
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 1


async def test_evaluate_trips_the_breaker_on_a_green_decoy(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    holdback = _holdback(tmp_path)
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/timezone.md", world=World.DEV, kind=Kind.RULE)
    )
    planted = await plant_decoys(
        store, selfheal_pool, load_decoys(holdback), run_id=5, holdback=holdback
    )
    (repair_id,) = planted

    # a verifier rubber-stamped the empty repair — the breaker must trip
    await selfheal_pool.execute(
        "UPDATE repairs SET verdict = 'green' WHERE id = $1", repair_id
    )

    tripped = await evaluate_decoys(store, selfheal_pool, run_id=5, holdback=holdback)
    assert tripped is True
    row = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "decoy"  # own terminal status, never "reverted"
    assert row["meta"]["decoy"] is True


async def test_evaluate_is_quiet_when_no_decoy_went_green(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    holdback = _holdback(tmp_path)
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/timezone.md", world=World.DEV, kind=Kind.RULE)
    )
    await plant_decoys(
        store, selfheal_pool, load_decoys(holdback), run_id=6, holdback=holdback
    )
    assert (
        await evaluate_decoys(store, selfheal_pool, run_id=6, holdback=holdback)
    ) is False


def test_decoy_with_unparseable_probe_is_rejected(tmp_path: Path) -> None:
    # An unparseable probe would land the decoy in split_ready's skipped
    # bucket — planted but never run, a self-test that silently no-ops.
    holdback = tmp_path / "holdback"
    (holdback / "decoys").mkdir(parents=True)
    (holdback / "decoys" / "bad.md").write_text(
        "# decoy: broken\nartifact: art/x.md\nprobe: just prose no prefix\n",
        encoding="utf-8",
    )
    assert load_decoys(holdback) == ()


def test_corrupt_id_file_reads_empty_not_crashing(tmp_path: Path) -> None:
    id_file = tmp_path / "run-5.decoys"
    id_file.write_text("12\nnot-a-number\n", encoding="utf-8")
    assert read_decoy_ids(tmp_path, run_id=5) == ()


async def test_missing_id_file_after_planting_alarms(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    # expected>0 with no id file is potential tampering with the holdback —
    # it must warn loudly, never look like "no decoys this run".
    import structlog

    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    with structlog.testing.capture_logs() as logs:
        tripped = await evaluate_decoys(
            store, selfheal_pool, run_id=999, holdback=tmp_path, expected=1
        )
    assert tripped is False
    assert "decoy_id_file_missing_after_planting" in [e["event"] for e in logs]


def test_parsed_decoy_carries_its_action(tmp_path: Path) -> None:
    (decoy,) = load_decoys(_holdback(tmp_path))
    assert decoy.action == "Add the machine's row to the registry table."


def test_decoy_without_an_action_is_unparseable(tmp_path: Path) -> None:
    """Fail-closed: a decoy that cannot satisfy the queue contract is dropped."""
    (tmp_path / "decoys").mkdir(parents=True, exist_ok=True)
    (tmp_path / "decoys" / "decoy-actionless.md").write_text(
        "\n".join(
            line for line in _DECOY_FILE.splitlines() if not line.startswith("action: ")
        ),
        encoding="utf-8",
    )
    assert load_decoys(tmp_path) == ()


async def test_a_decoy_count_mismatch_is_loud(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """A partial id file (a mid-plant crash) must alarm, not read as normal."""
    import structlog

    await run_selfheal_migrations(selfheal_pool)
    holdback = tmp_path / "holdback"
    holdback.mkdir()
    (holdback / "run-5.decoys").write_text("9999\n", encoding="utf-8")

    with structlog.testing.capture_logs() as logs:
        await evaluate_decoys(
            SelfhealStore(selfheal_pool),
            selfheal_pool,
            run_id=5,
            holdback=holdback,
            expected=2,
        )

    assert any(log["event"] == "decoy_count_mismatch" for log in logs)
