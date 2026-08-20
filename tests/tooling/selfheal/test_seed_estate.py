from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import asyncpg
import pytest

from tooling.selfheal.checker import run_checker
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.interlocks import DEFAULT_DOORS
from tooling.selfheal.model import Kind, RotSpeed, World
from tooling.selfheal.seed_estate import (
    _project_skill_category,
    enumerate_estate,
    seed_estate,
)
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


async def test_a_reseed_never_touches_an_existing_doors_value(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    # Runs 89-94 repaired with owner-open doors; f7b's B6 close then re-ran
    # the seeder with DEFAULTS and silently shut them (repair 1239). The
    # refresh owns only the ROW's existence, never its VALUE (the K8s
    # field-ownership / ON CONFLICT DO NOTHING shape): closing is the
    # breaker's, reopening is the owner's alone — the seeder is neither.
    repo, home = _fixture_tree(tmp_path)
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.set_state("doors", "open", reason="owner", changed_by="owner")

    await seed_estate(selfheal_pool, repo_root=repo, home=home)

    assert await store.get_state("doors") == "open"
    who = await selfheal_pool.fetchval("SELECT changed_by FROM state WHERE key='doors'")
    assert who == "owner", "the seeder must not even RE-STAMP an existing row"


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


def test_parts_are_registered_under_their_head(tmp_path: Path) -> None:
    """A3.1: the checker only ever read a directory's SKILL.md, so every other
    markdown file under a skill was invisible to rot and symbol drift."""
    repo, home = _fixture_tree(tmp_path)
    _write(repo / ".claude/skills/dev-plan/file-map.md")
    _write(home / "skills/good/references/deep.md")

    by_path = {s.path: s for s in enumerate_estate(repo, home)}

    part = by_path[".claude/skills/dev-plan/file-map.md"]
    assert part.kind is Kind.SKILL
    assert part.parent_path == ".claude/skills/dev-plan"
    assert part.rot_speed is None, "a part is clockless until f7b sets its clock"
    home_part = by_path[str(home / "skills/good/references/deep.md")]
    assert home_part.parent_path == str(home / "skills/good")
    assert home_part.rot_speed is None
    # The head's category is inherited, or f7b's per-part clock would be
    # unreachable: the passport queue asks for knowledge AND a clock (T6).
    assert part.category == "process"
    assert home_part.category == "knowledge"


def test_a_head_is_always_seeded_before_its_parts(tmp_path: Path) -> None:
    """The upsert resolves `parent_path` against rows that already exist, so
    the walk's ORDER is what keeps a part from landing unowned."""
    repo, home = _fixture_tree(tmp_path)
    _write(repo / ".claude/skills/dev-plan/file-map.md")

    paths = [s.path for s in enumerate_estate(repo, home)]

    assert paths.index(".claude/skills/dev-plan") < paths.index(
        ".claude/skills/dev-plan/file-map.md"
    )


def test_a_markdown_file_outside_every_head_is_not_a_part(tmp_path: Path) -> None:
    """The 79 `*-workspace` files: a directory with no SKILL.md is not a skill,
    so its markdown belongs to no head and is never registered."""
    repo, home = _fixture_tree(tmp_path)
    _write(home / "skills/bad-workspace/notes.md")

    paths = {s.path for s in enumerate_estate(repo, home)}

    assert str(home / "skills/bad-workspace/notes.md") not in paths


def test_a_prod_skill_gets_no_parts(tmp_path: Path) -> None:
    """CONTROL (green before and after) — §C15: `door_brain` is closed, so a
    prod part would be an artifact the machine may never repair.

    Zero prod parts exist today, which is exactly why the rule can only be
    seen here.
    """
    repo, home = _fixture_tree(tmp_path)
    _write(repo / "ai/surfaces/qa-assistant/call/skills/s1/extra.md")

    paths = {s.path for s in enumerate_estate(repo, home)}

    assert "ai/surfaces/qa-assistant/call/skills/s1" in paths
    assert "ai/surfaces/qa-assistant/call/skills/s1/extra.md" not in paths


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("dev-plan", "process"),
        ("dry", "process"),
        ("harden-skill", "process"),
        ("webapp-audit", "utility"),
        ("webapp-lint", "utility"),
        ("writing-python", "knowledge"),
        ("building-telegram-bots", "knowledge"),
        ("building-webapps", "knowledge"),
        ("running-infra", "knowledge"),
    ],
)
def test_repo_skill_categories(name: str, expected: str) -> None:
    """A1.2: knowledge is the DEFAULT, tools are named.

    The inverse (an explicit knowledge list) would hardcode f7b's four group
    names here — grill finding 2's mistake in a second place.
    """
    assert _project_skill_category(name) == expected


def test_the_live_repo_skills_keep_their_categories() -> None:
    """CONTROL: the ten pre-f7b heads must not move, and f7b's groups land
    as knowledge.

    Measured 2026-08-18: 7 process + 3 utility, 0 knowledge — the same set the
    old default produced, which is why this test cannot be the RED one. A new
    repo skill lands as knowledge on purpose (that is what f7b's four groups
    need); a new DOING skill adds its name to _UTILITY_REPO_SKILLS.

    The last assertion USED to read `"knowledge" not in by_category` ("no repo
    knowledge skill until f7b"). f7b arrived (groups staged in by commits
    `137759ba5`..`2c9d9e145`): its group heads are exactly the knowledge
    skills this repo is meant to have, so the promise is now EQUALITY — an
    accidental knowledge skill anywhere else fails it, and so does one of the
    four groups silently dropping out of the category (a subset check let
    that pass; Post-work silent-failure review).
    """
    seeds = {
        s.path: s
        for s in enumerate_estate(_REPO_ROOT, home=Path("/nonexistent"))
        if s.kind is Kind.SKILL and s.parent_path is None
    }

    by_category: dict[str, set[str]] = {}
    for path, seed in seeds.items():
        by_category.setdefault(seed.category or "", set()).add(Path(path).name)

    assert by_category["process"] == {
        "dev-design",
        "dev-execute",
        "dev-hand-off",
        "dev-plan",
        "dev-post-work",
        "dry",
        "harden-skill",
    }
    assert by_category["utility"] == {"webapp-audit", "webapp-lint", "webapp-test"}
    knowledge = by_category.get("knowledge", set())
    assert knowledge == {
        "writing-python",
        "building-telegram-bots",
        "building-webapps",
        "running-infra",
    }, f"knowledge heads must be EXACTLY f7b's four groups, got: {sorted(knowledge)}"


def test_a_repo_knowledge_skill_seeds_a_slow_clock(tmp_path: Path) -> None:
    """C2: without a clock, A1.1's selection switch would queue nothing —
    T6 makes a clock the passport queue's precondition."""
    repo, home = _fixture_tree(tmp_path)
    _write(repo / ".claude/skills/writing-python/SKILL.md")

    by_path = {s.path: s for s in enumerate_estate(repo, home)}

    knowledge = by_path[".claude/skills/writing-python"]
    assert knowledge.category == "knowledge"
    assert knowledge.rot_speed is RotSpeed.SLOW
    assert by_path[".claude/skills/webapp-audit"].rot_speed is None
    assert by_path[".claude/skills/dev-plan"].rot_speed is None


async def test_a_command_passport_survives_the_weekly_refresh(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """A5: f7b's three migrated tools keep the passports they hold today.

    The estate refresh runs at every run start and knows no passport but the
    ones it hardcodes — so the COALESCE in _UPSERT_ARTIFACT is what makes a
    command's stamp survive. The CHECK that fills it is selfheal-f10's.
    """
    repo, home = _fixture_tree(tmp_path)
    await run_selfheal_migrations(selfheal_pool)
    await seed_estate(selfheal_pool, repo_root=repo, home=home)
    await selfheal_pool.execute(
        "UPDATE artifacts SET verified_at = $1, verified_version = $2, "
        "rot_speed = 'slow' WHERE path = '.claude/commands/audit.md'",
        datetime(2026, 8, 4, tzinfo=UTC),
        "language-agnostic — no version-bearing claims",
    )

    await seed_estate(selfheal_pool, repo_root=repo, home=home)

    row = await selfheal_pool.fetchrow(
        "SELECT verified_at, verified_version, rot_speed FROM artifacts "
        "WHERE path = '.claude/commands/audit.md' AND invalid_at IS NULL"
    )
    assert row is not None
    assert row["verified_at"] is not None
    assert row["verified_version"] == "language-agnostic — no version-bearing claims"
    assert row["rot_speed"] == "slow", (
        "the clock is as much of the passport as the date"
    )


async def test_a_stamped_command_files_nothing_with_the_checker(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """The other half of A5: the record exists and NOTHING acts on it here.

    The silence comes from C3's clock rule, NOT from the row being a command:
    `scan_artifact` never looks at `kind`, so a command given BOTH a passport
    and a clock WOULD collect `rot_ttl_expired` like anything else. No command
    carries a clock today (measured: 10 rows, 0 clocks), and f10 owns the
    per-command probe that would justify setting one. Asserted here so the
    next reader meets the real reason instead of "commands are exempt".
    """
    repo, home = _fixture_tree(tmp_path)
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await seed_estate(selfheal_pool, repo_root=repo, home=home)
    # A passport, no clock — the shape f7b's three migrated tools arrive in.
    await selfheal_pool.execute(
        "UPDATE artifacts SET verified_at = $1 "
        "WHERE path = '.claude/commands/audit.md'",
        datetime(2026, 1, 1, tzinfo=UTC),
    )
    await selfheal_pool.execute(
        "UPDATE artifacts SET valid_from = $1", datetime(2026, 1, 1, tzinfo=UTC)
    )
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    await run_checker(
        selfheal_pool, store, repo_root=repo, run_id=run_id, today=date(2026, 7, 22)
    )

    # Scoped to the command: other artifacts in the fixture legitimately file
    # their own rows, and a global count would hide which one spoke.
    about_the_command = await selfheal_pool.fetchval(
        "SELECT count(*) FROM repairs r JOIN artifacts a ON a.id = r.artifact_id "
        "WHERE a.path = '.claude/commands/audit.md'"
    )
    assert about_the_command == 0
