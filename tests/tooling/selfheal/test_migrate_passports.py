"""The f7b passport migration: carry a stamp onto the part that inherits it.

25 of 27 home skills carry a passport — the whole ф6 investment — and a naive
move discards every one of them while the tree looks perfect: files present,
tests green, links intact. This script is what stops that (A1.4).

The MAPPING is f7b-time DATA: the part layout does not exist until f7b splits
the files, so a mapping written now would be a guess tested against itself
(grill finding 2). Every test here uses a SYNTHETIC mapping.
"""

from __future__ import annotations

from datetime import UTC, datetime

import asyncpg
import pytest

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.migrate_passports import Move, _claims, migrate_passports
from tooling.selfheal.model import FoundBy, Kind, RepairStatus, RotSpeed, World
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore

_STAMPED = datetime(2026, 7, 18, tzinfo=UTC)


async def _passported_skill(store: SelfhealStore, path: str) -> int:
    """A home skill exactly as ф6 left it: a passport and a clock."""
    return await store.upsert_artifact(
        ArtifactSeed(
            path=path,
            world=World.DEV,
            kind=Kind.SKILL,
            category="knowledge",
            rot_speed=RotSpeed.FAST,
            verified_version="PG 18.4 / asyncpg 0.31",
            verified_at=_STAMPED,
        )
    )


async def _part(store: SelfhealStore, path: str) -> int:
    """The clockless part row f7a's seeder produces (T3)."""
    return await store.upsert_artifact(
        ArtifactSeed(path=path, world=World.DEV, kind=Kind.SKILL, category="knowledge")
    )


async def _open_repair(
    store: SelfhealStore, path: str, *, seed_key: str, action: str = "fix the claim"
) -> int:
    rid = await store.insert_repair_seed(
        RepairSeed(
            seed_key=seed_key,
            found_by=FoundBy.CHECKER,
            repair_class="skill_content_stale",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path=path,
            probe="text: the claim matches the live truth",
            action=action,
        )
    )
    assert rid is not None
    return rid


async def test_a_move_carries_the_passport_and_retires_the_old_row(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await _passported_skill(store, "/home/x")
    await _part(store, ".claude/skills/g/x.md")
    rid = await _open_repair(store, "/home/x", seed_key="m-1")

    report = await migrate_passports(
        selfheal_pool, [Move("/home/x", (".claude/skills/g/x.md",))], dry_run=False
    )

    assert (report.stamped, report.invalidated, report.repairs_repointed) == (1, 1, 1)
    new = await selfheal_pool.fetchrow(
        "SELECT verified_at, verified_version, rot_speed, invalid_at FROM artifacts "
        "WHERE path = $1",
        ".claude/skills/g/x.md",
    )
    assert new is not None
    assert new["verified_at"] == _STAMPED
    assert new["verified_version"] == "PG 18.4 / asyncpg 0.31"
    assert new["rot_speed"] == "fast"
    assert new["invalid_at"] is None
    # `invalid_at` at MOVE time, not two mark-and-sweep Saturdays later —
    # otherwise TTL clocks fire audits at deleted directories for a fortnight.
    assert await selfheal_pool.fetchval(
        "SELECT invalid_at FROM artifacts WHERE path = '/home/x'"
    )
    assert (
        await selfheal_pool.fetchval(
            "SELECT a.path FROM repairs r JOIN artifacts a ON a.id = r.artifact_id "
            "WHERE r.id = $1",
            rid,
        )
        == ".claude/skills/g/x.md"
    )


async def test_a_dry_run_writes_nothing(selfheal_pool: asyncpg.Pool) -> None:
    """Dry-run is the DEFAULT: this script is the phase's highest-blast tool
    and a mis-typed mapping must cost nothing."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await _passported_skill(store, "/home/x")
    await _part(store, ".claude/skills/g/x.md")
    retired = "SELECT count(*) FROM artifacts WHERE invalid_at IS NOT NULL"
    before = await selfheal_pool.fetchval(retired)

    report = await migrate_passports(
        selfheal_pool, [Move("/home/x", (".claude/skills/g/x.md",))]
    )

    assert report.stamped == 1, "a dry run still REPORTS what it would do"
    assert await selfheal_pool.fetchval(retired) == before
    assert (
        await selfheal_pool.fetchval(
            "SELECT verified_at FROM artifacts WHERE path = $1",
            ".claude/skills/g/x.md",
        )
        is None
    )


async def test_many_to_one_follows_the_dominant_source(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """Two skills merge into one part: the part inherits the DOMINANT source's
    stamp, named in the mapping. Averaging two passports would assert a check
    that never happened."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await _passported_skill(store, "/home/dominant")
    await store.upsert_artifact(
        ArtifactSeed(
            path="/home/other",
            world=World.DEV,
            kind=Kind.SKILL,
            category="knowledge",
            rot_speed=RotSpeed.SLOW,
            verified_version="older check",
            verified_at=datetime(2026, 1, 1, tzinfo=UTC),
        )
    )
    await _part(store, ".claude/skills/g/merged.md")

    await migrate_passports(
        selfheal_pool,
        [
            Move("/home/dominant", (".claude/skills/g/merged.md",), dominant=True),
            Move("/home/other", (".claude/skills/g/merged.md",)),
        ],
        dry_run=False,
    )

    row = await selfheal_pool.fetchrow(
        "SELECT verified_at, verified_version FROM artifacts WHERE path = $1",
        ".claude/skills/g/merged.md",
    )
    assert row is not None
    assert row["verified_at"] == _STAMPED
    assert row["verified_version"] == "PG 18.4 / asyncpg 0.31"


async def test_a_prescription_still_naming_the_old_path_is_reported(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """The script re-points the FK, never the prose: a prescription naming old
    paths is f7b's data problem, so it is REPORTED and left alone."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await _passported_skill(store, "/home/x")
    await _part(store, ".claude/skills/g/x.md")
    rid = await _open_repair(
        store, "/home/x", seed_key="m-2", action="fix line 40 of /home/x/SKILL.md"
    )

    report = await migrate_passports(
        selfheal_pool, [Move("/home/x", (".claude/skills/g/x.md",))], dry_run=False
    )

    assert report.repairs_needing_text_review == (rid,)
    assert (
        await selfheal_pool.fetchval("SELECT action FROM repairs WHERE id = $1", rid)
        == "fix line 40 of /home/x/SKILL.md"
    ), "the wording is f7b's to rewrite, not this script's"


async def test_a_closed_repair_is_left_alone(selfheal_pool: asyncpg.Pool) -> None:
    """History points at the artifact it was actually about."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    old_id = await _passported_skill(store, "/home/x")
    await _part(store, ".claude/skills/g/x.md")
    closed = await selfheal_pool.fetchval(
        "INSERT INTO repairs (artifact_id, found_by, status, close_label, "
        "close_reason) VALUES ($1, 'checker', 'closed', 'obsolete', 'done') "
        "RETURNING id",
        old_id,
    )

    report = await migrate_passports(
        selfheal_pool, [Move("/home/x", (".claude/skills/g/x.md",))], dry_run=False
    )

    assert report.repairs_repointed == 0
    assert (
        await selfheal_pool.fetchval(
            "SELECT artifact_id FROM repairs WHERE id = $1", closed
        )
        == old_id
    )


async def test_an_unknown_old_path_raises_instead_of_silently_skipping(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """A silent skip is how a passport disappears without anyone noticing."""
    await run_selfheal_migrations(selfheal_pool)

    with pytest.raises(ValueError, match="no live artifact"):
        await migrate_passports(
            selfheal_pool, [Move("/home/never", (".claude/skills/g/x.md",))]
        )


def test_an_empty_new_paths_is_rejected_at_construction() -> None:
    """A move with no targets used to survive until `next(iter(...))` deep
    inside the per-move transaction loop and die as a bare StopIteration —
    a malformed f7b mapping must fail at load, loudly."""
    with pytest.raises(ValueError, match="new_paths"):
        Move("/home/a", ())


def test_a_duplicated_target_inside_one_move_is_one_claim() -> None:
    """A path repeated in ONE move's own list is a mapping typo, not two
    competing sources — it must not read as a dominant-claim conflict."""
    owner = _claims([Move("/home/a", (".claude/skills/g/m.md",) * 2)])

    assert owner[".claude/skills/g/m.md"].old_path == "/home/a"


def test_two_dominant_claims_for_one_target_raise() -> None:
    """`Move.dominant`'s contract — exactly one source may claim a target —
    is ENFORCED, not hoped: last-dominant-wins would silently pick which
    passport survives, and a silent pick is the failure mode this whole
    script exists to prevent."""
    with pytest.raises(ValueError, match="dominant"):
        _claims(
            [
                Move("/home/a", (".claude/skills/g/m.md",), dominant=True),
                Move("/home/b", (".claude/skills/g/m.md",), dominant=True),
            ]
        )


def test_shared_target_with_no_dominant_source_raises() -> None:
    """Several sources feeding one part with NONE flagged dominant is
    list-order roulette — the mapping must say which stamp the part gets."""
    with pytest.raises(ValueError, match="dominant"):
        _claims(
            [
                Move("/home/a", (".claude/skills/g/m.md",)),
                Move("/home/b", (".claude/skills/g/m.md",)),
            ]
        )


async def test_an_unknown_new_path_raises_too(selfheal_pool: asyncpg.Pool) -> None:
    """The target must already be registered — f7a's seeder makes the part
    rows, so a missing one means the mapping names a file that was never
    created."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await _passported_skill(store, "/home/x")

    with pytest.raises(ValueError, match="no live artifact"):
        await migrate_passports(
            selfheal_pool, [Move("/home/x", (".claude/skills/g/never.md",))]
        )
