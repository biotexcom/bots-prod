from __future__ import annotations

from pathlib import Path

import asyncpg

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.interlocks import DEFAULT_DOORS
from tooling.selfheal.model import Kind, RotSpeed, World
from tooling.selfheal.seed_estate import enumerate_estate, seed_estate
from tooling.selfheal.store import SelfhealStore

_REPO_ROOT = Path(__file__).resolve().parents[3]


def _write(path: Path, text: str = "x\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fixture_tree(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    home = tmp_path / "home"
    _write(repo / ".claude/rules/a.md")
    _write(repo / ".claude/commands/audit.md")
    _write(repo / ".claude/hooks/session-start.sh")
    _write(repo / ".claude/skills/dev-plan/SKILL.md")
    _write(repo / ".claude/skills/webapp-audit/SKILL.md")
    _write(repo / "CLAUDE.md")
    # a TOOL seed; the tooling/selfheal dir written below must stay OUT
    _write(repo / "tooling/dry/check.sh")
    _write(repo / "ai/surfaces/x/CLAUDE.md")
    _write(repo / "ai/surfaces/x/.claude/rules/r.md")
    _write(repo / "ai/common/rules/c.md")
    _write(repo / "ai/surfaces/qa-assistant/call/skills/s1/SKILL.md")
    _write(home / "skills/good/SKILL.md")
    (home / "skills/bad-workspace").mkdir(parents=True)
    # has_battery is read from the REAL manifest — the fixture models a repo,
    # and copying it keeps the flags honest instead of re-typing them here.
    manifest = repo / "tooling/selfheal/batteries/manifest.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        (_REPO_ROOT / "tooling/selfheal/batteries/manifest.json").read_text(
            encoding="utf-8"
        ),
        encoding="utf-8",
    )
    return repo, home


def test_enumerates_all_groups(tmp_path: Path) -> None:
    repo, home = _fixture_tree(tmp_path)

    seeds = enumerate_estate(repo, home)

    assert {(s.path, s.world, s.kind, s.category) for s in seeds} == {
        (".claude/rules/a.md", World.DEV, Kind.RULE, None),
        (".claude/commands/audit.md", World.DEV, Kind.COMMAND, None),
        (".claude/hooks/session-start.sh", World.DEV, Kind.HOOK, None),
        (".claude/skills/dev-plan", World.DEV, Kind.SKILL, "process"),
        (".claude/skills/webapp-audit", World.DEV, Kind.SKILL, "utility"),
        ("CLAUDE.md", World.DEV, Kind.BRAIN, None),
        ("tooling/dry", World.DEV, Kind.TOOL, None),
        (str(home / "skills/good"), World.DEV, Kind.SKILL, "knowledge"),
        ("ai/surfaces/x/CLAUDE.md", World.PROD, Kind.BRAIN, None),
        ("ai/surfaces/x/.claude/rules/r.md", World.PROD, Kind.RULE, None),
        ("ai/common/rules/c.md", World.PROD, Kind.RULE, None),
        (
            "ai/surfaces/qa-assistant/call/skills/s1",
            World.PROD,
            Kind.SKILL,
            "user_behavior",
        ),
    }


def test_rot_overrides_applied(tmp_path: Path) -> None:
    repo, home = _fixture_tree(tmp_path)
    _write(home / "skills/telegram-features/SKILL.md")
    _write(home / "skills/postgres-patterns/SKILL.md")
    _write(home / "skills/try-except/SKILL.md")
    _write(home / "skills/python-idioms/SKILL.md")

    by_path = {s.path: s for s in enumerate_estate(repo, home)}

    assert by_path[str(home / "skills/telegram-features")].rot_speed is RotSpeed.FAST
    assert by_path[str(home / "skills/python-idioms")].rot_speed is RotSpeed.MEDIUM
    assert by_path[str(home / "skills/good")].rot_speed is RotSpeed.SLOW
    assert by_path[str(home / "skills/try-except")].category == "utility"
    passported = by_path[str(home / "skills/postgres-patterns")]
    assert passported.verified_version == "PG 18.4 / asyncpg 0.31"
    assert passported.verified_at is not None


def test_battery_flag_comes_from_the_manifest(tmp_path: Path) -> None:
    """The corrupt hand-typed registry is gone (design E9).

    rules-gate.sh has had real battery-c coverage all along and was still
    flagged has_battery=false, because the old frozenset was transcribed from
    an audit note rather than read from the runnable files.
    """
    repo, home = _fixture_tree(tmp_path)
    _write(repo / ".claude/hooks/require-harden-marker.sh")
    _write(repo / ".claude/hooks/rules-gate.sh")
    # A hook the manifest does NOT list — every real one is covered now, so
    # the uncovered case needs a name that is not in it.
    _write(repo / ".claude/hooks/brand-new-unjudged.sh")

    by_path = {s.path: s for s in enumerate_estate(repo, home)}

    assert by_path[".claude/hooks/rules-gate.sh"].has_battery is True
    assert by_path[".claude/hooks/session-start.sh"].has_battery is True
    assert by_path[".claude/hooks/require-harden-marker.sh"].has_battery is True
    # unlisted => flagged false => that hook's door is mechanically shut,
    # which is what makes a newly wired hook unrepairable until it has a judge
    assert by_path[".claude/hooks/brand-new-unjudged.sh"].has_battery is False


async def test_seed_estate_idempotent_and_seeds_doors(
    tmp_path: Path, selfheal_pool: asyncpg.Pool
) -> None:
    repo, home = _fixture_tree(tmp_path)
    await run_selfheal_migrations(selfheal_pool)

    first = await seed_estate(selfheal_pool, repo_root=repo, home=home)
    second = await seed_estate(selfheal_pool, repo_root=repo, home=home)

    assert first == second == 12
    live = await selfheal_pool.fetchval(
        "SELECT count(*) FROM artifacts WHERE invalid_at IS NULL"
    )
    assert live == 12
    assert await SelfhealStore(selfheal_pool).get_state("doors") == "closed"


async def test_refresh_can_leave_the_breaker_alone(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    # The conductor refreshes the registry at EVERY run start (f3 T9 step 3a).
    # Closing the doors there would shut them immediately before the repair
    # loop reads them, and would erase an owner's reopen — reopening is the
    # owner's alone.
    repo, home = _fixture_tree(tmp_path)
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.set_state("doors", "open", reason="owner", changed_by="owner")

    await seed_estate(selfheal_pool, repo_root=repo, home=home, close_doors=False)
    assert await store.get_state("doors") == "open"

    # ф1 provisioning still closes them (unchanged default)
    await seed_estate(selfheal_pool, repo_root=repo, home=home)
    assert await store.get_state("doors") == "closed"


def test_enumeration_covers_every_installed_hook_and_rule(tmp_path: Path) -> None:
    # Registry-completeness (repair 55): every installed hook .sh and rule .md
    # must be enumerated by the seed - a new hook/rule that the estate walk
    # misses would silently lack a passport row.
    repo_root = Path(__file__).resolve().parents[3]
    seeds = {s.path for s in enumerate_estate(repo_root, home=tmp_path)}
    hooks = {
        p.relative_to(repo_root).as_posix()
        for p in repo_root.glob(".claude/hooks/*.sh")
    }
    rules = {
        p.relative_to(repo_root).as_posix()
        for p in repo_root.glob(".claude/rules/*.md")
    }
    assert hooks <= seeds and rules <= seeds


async def test_the_per_kind_doors_are_seeded_once(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """Seeded when absent, NEVER overwritten — the conductor re-seeds weekly."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.set_state("door_hook", "closed", reason="owner", changed_by="owner")
    repo, home = _fixture_tree(tmp_path)

    await seed_estate(selfheal_pool, repo_root=repo, home=home)

    for key, default in DEFAULT_DOORS.items():
        value = await store.get_state(key)
        assert value is not None, f"{key} was never seeded"
        assert value == ("closed" if key == "door_hook" else default)


def test_a_shadow_bundle_is_not_an_estate_artifact(tmp_path: Path) -> None:
    """A candidate is its repair row's artifact, never an estate row: a bundle
    registered as a hook would collect its own rot clock, its own TTL repairs
    and its own door check for the two weeks it exists (design §3 row 3).

    RED PROVEN on the live tree 2026-08-12: the pre-fix glob
    `.claude/hooks/**/*.sh` returned a planted
    `.claude/hooks/shadows/demo/demo.sh`.
    """
    repo, home = _fixture_tree(tmp_path)
    _write(repo / ".claude/hooks/demo-gate.sh")
    _write(repo / ".claude/hooks/shadows/demo-gate/demo-gate.sh")
    _write(repo / ".claude/hooks/shadows/demo-gate/lib-demo.sh")

    paths = {seed.path for seed in enumerate_estate(repo, home)}

    assert ".claude/hooks/demo-gate.sh" in paths
    assert not any("shadows/" in path for path in paths)
