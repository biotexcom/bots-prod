"""Seed the estate registry: one artifact row per instruction file (design §3-A).

The estate is AUTO-ENUMERATED from the filesystem — the 2026-07-18 audit is the
source of the small hand-transcribed overrides below (rot tiers §1, battery
flags §5), not a runtime input. Rerunning is safe: every row upserts on its
live path, and `state.doors` is written only when ABSENT — a refresh never
touches the breaker's value (repair 1239).

Run: uv run python -m tooling.selfheal.seed_estate
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.db.pool import open_selfheal_pool
from tooling.selfheal.engine.batteries import load_manifest
from tooling.selfheal.engine.interlocks import (
    DEFAULT_DOORS,
    TRIAL_RUNS,
    TRIAL_RUNS_LEFT_KEY,
)
from tooling.selfheal.model import Kind, RotSpeed, World
from tooling.selfheal.store import ArtifactSeed, SelfhealStore

logger = structlog.get_logger(__name__)

_PROCESS_SKILL_PREFIXES = ("dev-",)
_PROCESS_SKILL_NAMES = frozenset({"dry", "harden-skill"})

# Rot tiers — audit §1 "Rot risk" column (HIGH -> fast, MED/MED-HIGH/LOW-MED ->
# medium, LOW and methodology skills -> slow).
_FAST_ROT_SKILLS = (
    "telegram-features",
    "telegram-webapp",
    "webapp-styles",
    "vanilla-js-modern",
    "js-performance",
    "mobile-form-ux",
    "docker-patterns",
    "postgres-patterns",
)
_MEDIUM_ROT_SKILLS = (
    "ios-telegram-style",
    "async-python-patterns",
    "python-idioms",
    "python-design-patterns",
    "structured-logging",
    "redis-patterns",
    "fastapi-patterns",
    "docker-networking-images",
    "python-testing-strategies",
    "webapp-testing",
    "test-quality",
    "error-handling-patterns",
    "python-performance",
    "webapp-architecture",
)
_ROT: dict[str, RotSpeed] = dict.fromkeys(
    _FAST_ROT_SKILLS, RotSpeed.FAST
) | dict.fromkeys(_MEDIUM_ROT_SKILLS, RotSpeed.MEDIUM)
# The park's only passport today (audit §1: postgres-patterns' dated line).
# Top-level `tooling/` dirs that get NO artifact row — see `_tool_seeds`.
_UNSEEDED_TOOL_DIRS = frozenset({"selfheal", "mcp", "__pycache__"})

_PASSPORT_VERSION = "PG 18.4 / asyncpg 0.31"
_PASSPORT_AT = datetime(2026, 7, 18, tzinfo=UTC)
# Methodology skills — knowledge is not their subject (audit §1 last row).
_UTILITY_GLOBAL_SKILLS = frozenset({"pre-mortem", "tighten-types", "try-except"})


#: The repo twin of `_UTILITY_GLOBAL_SKILLS`: a repo skill that DOES something
#: to a target rather than answering a question. Knowledge is the DEFAULT, so
#: f7b's four group folders arrive audited with no edit here (selfheal-f7a) — an
#: explicit knowledge list would hardcode f7b's names in a second place.
_UTILITY_REPO_SKILLS = frozenset({"webapp-audit", "webapp-lint", "webapp-test"})


def _project_skill_category(name: str) -> str:
    if name in _PROCESS_SKILL_NAMES or name.startswith(_PROCESS_SKILL_PREFIXES):
        return "process"
    if name in _UTILITY_REPO_SKILLS:
        return "utility"
    return "knowledge"


def _repo_seed(
    repo_root: Path,
    path: Path,
    *,
    world: World,
    kind: Kind,
    category: str | None = None,
    has_battery: bool = False,
    rot_speed: RotSpeed | None = None,
) -> ArtifactSeed:
    """One repo-relative artifact seed (absolute paths belong to home skills)."""
    return ArtifactSeed(
        path=path.relative_to(repo_root).as_posix(),
        world=world,
        kind=kind,
        category=category,
        has_battery=has_battery,
        rot_speed=rot_speed,
    )


def _part_seeds(
    head_dir: Path, *, head_path: str, category: str | None, repo_root: Path | None
) -> list[ArtifactSeed]:
    """Every markdown part hanging off one skill head, clockless by default.

    The checker only ever read a directory's SKILL.md, so the parts
    were invisible to rot and symbol drift. They are registered with NO clock —
    a part whose volatile facts are pointers cannot rot, and f7b sets a clock
    per part deliberately (f7a only makes the clock recordable).

    The head's CATEGORY is inherited, because the passport queue asks for a
    knowledge skill WITH a clock: a category-less part could never be audited
    even after f7b clocked it, which would make the clock unreachable.

    `repo_root` is None for the HOME loop, whose paths are absolute; it builds
    ArtifactSeed directly rather than going through `_repo_seed`, which is
    repo-relative by contract.
    """
    return [
        ArtifactSeed(
            path=(
                part.relative_to(repo_root).as_posix()
                if repo_root is not None
                else str(part)
            ),
            world=World.DEV,
            kind=Kind.SKILL,
            category=category,
            parent_path=head_path,
        )
        for part in sorted(head_dir.rglob("*.md"))
        if part.name != "SKILL.md"
    ]


def _tool_seeds(repo_root: Path) -> list[ArtifactSeed]:
    """Machine-auxiliary tooling, ONE artifact per top-level dir.

    A dir-level artifact makes a repair's lease cover the whole toolset
    (owner 2026-08-03; repairs 19/23 had no home). tooling/selfheal/** is
    EXCLUDED on purpose: the machine must never repair its own engine or
    judges (verify-the-verifier).

    tooling/mcp/** is excluded for the neighbouring reason (queue §5a): those
    servers hold an MTProto session and a production bot token, and can create
    supergroups, kick people and rewrite prod rows. An unattended repair must not
    be able to edit the one tool whose mistakes land on real people's chats —
    the owner invokes it by hand, and he changes it by hand.
    """
    tool_home = repo_root / "tooling"
    if not tool_home.is_dir():
        return []
    return [
        _repo_seed(repo_root, tool_dir, world=World.DEV, kind=Kind.TOOL)
        for tool_dir in sorted(p for p in tool_home.iterdir() if p.is_dir())
        if tool_dir.name not in _UNSEEDED_TOOL_DIRS
    ]


def _hook_seeds(repo_root: Path, covered: set[str]) -> list[ArtifactSeed]:
    """One passport per INSTALLED hook — never a shadow candidate.

    A candidate is its REPAIR ROW's artifact (selfheal-hook-shadow §3 row 3):
    registered as a hook it would collect its own rot clock, its own TTL
    repairs and its own door check for the two weeks it exists — and then
    vanish at the enforce swap, leaving a dangling passport behind.
    """
    seeds: list[ArtifactSeed] = []
    for hook in sorted(repo_root.glob(".claude/hooks/**/*.sh")):
        rel = hook.relative_to(repo_root).as_posix()
        if "shadows/" in rel:
            continue
        seeds.append(
            _repo_seed(
                repo_root,
                hook,
                world=World.DEV,
                kind=Kind.HOOK,
                has_battery=rel in covered,
            )
        )
    return seeds


def enumerate_estate(repo_root: Path, home: Path) -> tuple[ArtifactSeed, ...]:
    """Walk the instruction estate and build one passport seed per artifact."""
    seeds: list[ArtifactSeed] = []
    # Coverage comes from the battery manifest, never a hand-transcribed list:
    # the old frozenset was copied from an audit's "scenario recorded" note and
    # had drifted from the runnable files (rules-gate.sh had real battery-c
    # coverage yet was flagged has_battery=false — design E9).
    covered = set(load_manifest(repo_root))

    for rule in sorted(repo_root.glob(".claude/rules/*.md")):
        seeds.append(_repo_seed(repo_root, rule, world=World.DEV, kind=Kind.RULE))
    for command in sorted(repo_root.glob(".claude/commands/*.md")):
        seeds.append(_repo_seed(repo_root, command, world=World.DEV, kind=Kind.COMMAND))
    seeds.extend(_hook_seeds(repo_root, covered))
    for skill in sorted(repo_root.glob(".claude/skills/*/SKILL.md")):
        category = _project_skill_category(skill.parent.name)
        seeds.append(
            _repo_seed(
                repo_root,
                skill.parent,
                world=World.DEV,
                kind=Kind.SKILL,
                category=category,
                # A repo knowledge skill needs a clock, or the checker's
                # truth-based selection would queue nothing (a clock is the
                # passport queue's precondition — wants_passport_audit).
                # Process and utility repo skills stay clockless, as today.
                rot_speed=RotSpeed.SLOW if category == "knowledge" else None,
            )
        )
        # Immediately after its head, never in a second pass: the upsert
        # resolves `parent_path` against rows that already exist.
        seeds.extend(
            _part_seeds(
                skill.parent,
                head_path=skill.parent.relative_to(repo_root).as_posix(),
                category=category,
                repo_root=repo_root,
            )
        )
    seeds.extend(_tool_seeds(repo_root))
    dev_brain = repo_root / "CLAUDE.md"
    if dev_brain.is_file():
        seeds.append(_repo_seed(repo_root, dev_brain, world=World.DEV, kind=Kind.BRAIN))

    for skill in sorted(home.glob("skills/*/SKILL.md")):
        name = skill.parent.name
        category = "utility" if name in _UTILITY_GLOBAL_SKILLS else "knowledge"
        seeds.append(
            ArtifactSeed(
                path=str(skill.parent),
                world=World.DEV,
                kind=Kind.SKILL,
                category=category,
                rot_speed=_ROT.get(name, RotSpeed.SLOW),
                verified_version=(
                    _PASSPORT_VERSION if name == "postgres-patterns" else None
                ),
                verified_at=(_PASSPORT_AT if name == "postgres-patterns" else None),
            )
        )
        seeds.extend(
            _part_seeds(
                skill.parent,
                head_path=str(skill.parent),
                category=category,
                repo_root=None,
            )
        )

    for brain in sorted(repo_root.glob("ai/**/CLAUDE.md")):
        seeds.append(_repo_seed(repo_root, brain, world=World.PROD, kind=Kind.BRAIN))
    prod_rules = sorted(
        [
            *repo_root.glob("ai/common/rules/*.md"),
            *repo_root.glob("ai/surfaces/*/.claude/rules/*.md"),
        ]
    )
    for rule in prod_rules:
        seeds.append(_repo_seed(repo_root, rule, world=World.PROD, kind=Kind.RULE))
    for skill in sorted(repo_root.glob("ai/surfaces/qa-assistant/*/skills/*/SKILL.md")):
        seeds.append(
            _repo_seed(
                repo_root,
                skill.parent,
                world=World.PROD,
                kind=Kind.SKILL,
                category="user_behavior",
            )
        )
    return tuple(seeds)


#: Kinds whose existence is NOT a file on disk. A `package:` row records an
#: installed plugin and a `memory` row lives behind a door the machine may not
#: open — neither can be looked up by walking the estate, so neither is ever
#: swept. Measured before this was written: the naive filesystem check called
#: 13 package rows dead against 4 real ghosts.
_UNSWEEPABLE_KINDS = ("package", "memory")

#: How many CONSECUTIVE scans must miss an artifact before it is retired. The
#: registry is walked while sessions branch, stage and move files, so one
#: absence is not proof of anything — the container-registry GC docs warn in
#: their own words that sweeping while the world writes "leads to a corrupted
#: image". Two in a row is evidence.
_MISSES_BEFORE_RETIRING = 2


async def orphan_parts(pool: asyncpg.Pool, head_id: int) -> int:
    """Detach a head's parts instead of invalidating them; returns how many.

    Kubernetes' orphan option, for a head that is SUPERSEDED rather than
    retired — f7b replaces a head while its parts live on under a new one.
    Unused inside f7a on purpose: the cascade below is the retire path, and
    this is the other half of the same decision, written where its reader
    will look for it.
    """
    detached: int = await pool.fetchval(
        "WITH detached AS ("
        "  UPDATE artifacts SET parent_id = NULL"
        "  WHERE parent_id = $1 AND invalid_at IS NULL RETURNING id"
        ") SELECT count(*) FROM detached",
        head_id,
    )
    if detached:
        logger.info("artifact_parts_orphaned", head=head_id, parts=detached)
    return detached


async def sweep_vanished(pool: asyncpg.Pool, *, present: set[str]) -> int:
    """The SWEEP half of mark-and-sweep; returns how many rows were retired.

    `seed_estate` is the MARK phase — it walks the estate and upserts what it
    finds — and until now nothing ever swept what it did not. The registry
    could only grow: three skills deleted on 2026-07-21 (`9f33d6381`) were
    still registered, rot-checked and warned about a month later.

    Nothing is DELETED. A first miss stamps `meta.missing_since`; a second
    consecutive miss sets `invalid_at`, the column every live query already
    filters on, so the row stops being work while its history stays readable
    — Kubernetes' shape, where a doomed object keeps its `deletionTimestamp`
    and "remains visible through the API until the deletion process is
    complete". An artifact that reappears has its strike cleared.
    """
    rows = await pool.fetch(
        "SELECT id, path, meta FROM artifacts "
        "WHERE invalid_at IS NULL AND kind <> ALL($1::text[])",
        list(_UNSWEEPABLE_KINDS),
    )
    retired: list[str] = []
    for row in rows:
        if row["path"] in present:
            # Forgiven: a strike only counts while the absence is unbroken.
            if (row["meta"] or {}).get("missing_since"):
                await pool.execute(
                    "UPDATE artifacts SET meta = meta - 'missing_since' "
                    "- 'missing_strikes' WHERE id = $1",
                    row["id"],
                )
            continue
        misses = int((row["meta"] or {}).get("missing_strikes") or 0) + 1
        if misses < _MISSES_BEFORE_RETIRING:
            await pool.execute(
                "UPDATE artifacts SET meta = meta || jsonb_build_object("
                "  'missing_since', now()::text, 'missing_strikes', $2::int) "
                "WHERE id = $1",
                row["id"],
                misses,
            )
            logger.info("estate_artifact_missing", path=row["path"], strikes=misses)
            continue
        await pool.execute(
            "UPDATE artifacts SET invalid_at = now(), "
            "meta = meta || jsonb_build_object('missing_strikes', $2::int) "
            "WHERE id = $1",
            row["id"],
            misses,
        )
        # The cascade, in the same pass as the retirement it follows:
        # a live part under a retired head would keep its rot clock and its
        # budget share for an artifact that no longer exists. It is NOT an
        # ON DELETE CASCADE FK because no registry row is ever DELETEd —
        # that FK would read as done and never fire (selfheal-f7a grill).
        await pool.execute(
            "UPDATE artifacts SET invalid_at = now() "
            "WHERE parent_id = $1 AND invalid_at IS NULL",
            row["id"],
        )
        retired.append(row["path"])
    if retired:
        # Named, never a count: the owner reads the chat and cannot open the
        # DB, so "3 artifacts retired" tells him nothing he can act on.
        logger.warning("estate_artifacts_retired", paths=retired, count=len(retired))
    return len(retired)


async def seed_estate(pool: asyncpg.Pool, *, repo_root: Path, home: Path) -> int:
    """Upsert every enumerated artifact; return how many rows were written.

    The seeder owns only the EXISTENCE of the `doors` row, never its VALUE
    (repair 1239: a routine re-seed at f7b's close carried the old
    `close_doors=True` provisioning default and silently shut doors the
    owner had opened — the exact clobber the K8s field-ownership /
    `ON CONFLICT DO NOTHING` seeding shape exists to prevent). Closing is
    the breaker's job, reopening is the owner's alone; a fresh estate gets
    its one-time `doors='closed'` row from `_seed_missing_doors` below.
    """
    logger.info("estate_seed_started", run_label="f1-provision", repo=str(repo_root))
    store = SelfhealStore(pool)
    seeds = enumerate_estate(repo_root, home)
    for seed in seeds:
        await store.upsert_artifact(seed)
    # SWEEP, right after the MARK it depends on: `seeds` IS the mark set, so
    # the two phases can never read a different tree.
    await sweep_vanished(pool, present={seed.path for seed in seeds})
    await _seed_missing_doors(store)
    logger.info(
        "estate_parts_registered",
        count=sum(1 for seed in seeds if seed.parent_path is not None),
    )
    logger.info("estate_seed_completed", run_label="f1-provision", rows=len(seeds))
    return len(seeds)


async def _seed_missing_doors(store: SelfhealStore) -> None:
    """Write the breaker row and each per-kind door ONCE; never overwrite.

    Insert-if-absent is the seeder's ONLY door verb (repair 1239): the
    conductor re-seeds at every run start, and overwriting would silently
    erase the owner's reopen or a door he had shut.
    """
    if await store.get_state("doors") is None:
        await store.set_state(
            "doors",
            "closed",
            reason="f1 provisioning default — a fresh estate starts closed "
            "(D27.2: reopen = owner)",
            changed_by="f1-seed",
        )
    for key, value in DEFAULT_DOORS.items():
        if await store.get_state(key) is None:
            await store.set_state(
                key,
                value,
                reason="f5a seed — per-kind door (design §4.5)",
                changed_by="f5a-seed",
            )
    # The trial counter is seeded ONCE too: the owner spends it by saying ok
    # (set_state to 0), and a weekly re-seed must never hand it back.
    if await store.get_state(TRIAL_RUNS_LEFT_KEY) is None:
        await store.set_state(
            TRIAL_RUNS_LEFT_KEY,
            str(TRIAL_RUNS),
            reason="f5a seed — the first two runs land on a trial branch (D27.2)",
            changed_by="f5a-seed",
        )


async def _main() -> None:
    setup_logging(json_logs=False)
    repo_root = Path(__file__).resolve().parents[2]
    home = Path.home() / ".claude"
    async with open_selfheal_pool() as pool:
        await run_selfheal_migrations(pool)
        rows = await seed_estate(pool, repo_root=repo_root, home=home)
    print(f"estate rows upserted: {rows}")


if __name__ == "__main__":
    asyncio.run(_main())
