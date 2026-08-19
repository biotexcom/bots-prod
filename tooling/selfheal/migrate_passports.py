"""Carry a passport from a retired registry row onto the part that inherits it.

25 of 27 home skills carry a passport — the whole ф6 investment — and moving a
skill into the repo without this discards every one of them while the tree
looks perfect: files present, tests green, links intact (selfheal-f7a).

The MAPPING is f7b-time DATA, never f7a-time code: the part layout does not
exist until f7b splits the files, so a mapping hardcoded here would be a guess
tested against its own guess (settled at the f7a design grill; rehearsal
evidence in commit b98922f80). It arrives as an input file.

Run (dry-run is the DEFAULT — `--apply` is required to write):

    uv run python -m tooling.selfheal.migrate_passports --mapping moves.json
    uv run python -m tooling.selfheal.migrate_passports --mapping moves.json --apply

`moves.json` is a list of objects:

    [{"old_path": "/root/.claude/skills/postgres-patterns",
      "new_paths": [".claude/skills/writing-python/postgres.md"],
      "dominant": true}]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.db.pool import open_selfheal_pool

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class Move:
    """One old registry row and the part(s) that inherit it (f7b-time DATA)."""

    old_path: str
    new_paths: tuple[str, ...]
    #: With several sources feeding ONE part, the stamp follows the source
    #: flagged here. Averaging two passports would assert a check that never
    #: happened, so exactly one source may claim a target.
    dominant: bool = False

    def __post_init__(self) -> None:
        # A target-less move used to survive until `next(iter(...))` deep in
        # the per-move transaction loop and die as a bare StopIteration — a
        # malformed mapping fails at load instead, like every other bad input.
        if not self.new_paths:
            raise ValueError(f"move for {self.old_path!r} has empty new_paths")


@dataclass(frozen=True, slots=True)
class MigrationReport:
    """What the run did — or, in a dry run, what it would have done."""

    stamped: int
    invalidated: int
    repairs_repointed: int
    #: Non-terminal repairs whose prescription TEXT still names the old path —
    #: reported, never rewritten: that wording is f7b's data, not this
    #: script's, and a regex over a prescription is how a fixer gets a
    #: mangled work order.
    repairs_needing_text_review: tuple[int, ...]


class UnknownArtifact(ValueError):
    """A mapping named a path no live registry row owns.

    Its own type, not a bare ValueError: the CLI catches this to exit 1, and a
    bare `except ValueError` there would also swallow one raised deep inside
    asyncpg and report it as a bad mapping. Subclasses ValueError so existing
    callers (and `pytest.raises(ValueError)`) keep working.
    """


class ConflictingClaim(ValueError):
    """A target is claimed by several moves without a single dominant owner.

    `Move.dominant`'s contract is "exactly one source may claim a target";
    resolving the conflict by list order instead would silently pick which
    passport survives — the same silent-loss failure mode `UnknownArtifact`
    exists to prevent, so it fails the same loud way.
    """


_LIVE_ID = """\
SELECT id FROM artifacts WHERE path = $1 AND invalid_at IS NULL
"""

_PASSPORT = """\
SELECT verified_version, verified_at, rot_speed FROM artifacts WHERE id = $1
"""

#: The stamp is written whole — a part inheriting a date without its clock
#: would be off the freshness regime entirely (the selfheal-f7a no-clock rule).
_CARRY = """\
UPDATE artifacts SET verified_version = $2, verified_at = $3, rot_speed = $4
WHERE id = $1
"""

#: Only NON-terminal rows follow the artifact: closed history keeps pointing
#: at the artifact it was actually about.
_REPOINT = """\
UPDATE repairs SET artifact_id = $2
WHERE artifact_id = $1 AND status <> 'closed'
RETURNING id, action, red_evidence
"""

_OPEN_REPAIR_TEXT = """\
SELECT id, action, red_evidence FROM repairs
WHERE artifact_id = $1 AND status <> 'closed'
"""


async def _resolve(pool: asyncpg.Pool, path: str) -> int:
    """The live artifact id for `path`, or a loud failure.

    A silent skip is how a passport disappears without anyone noticing — the
    one failure mode this whole script exists to prevent.
    """
    artifact_id: int | None = await pool.fetchval(_LIVE_ID, path)
    if artifact_id is None:
        raise UnknownArtifact(f"no live artifact at {path!r}")
    return artifact_id


def _claims(moves: Sequence[Move]) -> dict[str, Move]:
    """Which move owns each target — the single dominant one when several compete."""
    claimants: dict[str, list[Move]] = {}
    for move in moves:
        for target in move.new_paths:
            movers = claimants.setdefault(target, [])
            # A path repeated inside ONE move's own list is a mapping typo,
            # not a second competing source — deduped so it cannot read as a
            # dominant-claim conflict.
            if move not in movers:
                movers.append(move)
    owner: dict[str, Move] = {}
    for target, movers in claimants.items():
        if len(movers) == 1:
            owner[target] = movers[0]
            continue
        dominant = [move for move in movers if move.dominant]
        if len(dominant) != 1:
            raise ConflictingClaim(
                f"{target!r} is claimed by {len(movers)} moves with "
                f"{len(dominant)} dominant sources — exactly one source "
                "may claim a target"
            )
        owner[target] = dominant[0]
    return owner


async def migrate_passports(
    pool: asyncpg.Pool, moves: Sequence[Move], *, dry_run: bool = True
) -> MigrationReport:
    """Carry every mapped passport, retire every old row, re-point live work.

    Each move runs in ONE transaction, so a failure halfway through leaves
    that move untouched rather than half-applied.
    """
    owner = _claims(moves)
    stamped = 0
    invalidated = 0
    repointed = 0
    needs_review: list[int] = []

    for move in moves:
        old_id = await _resolve(pool, move.old_path)
        # Every target is resolved (so a typo in ANY of them fails loudly),
        # but only the ones this move OWNS receive the stamp.
        target_ids = {path: await _resolve(pool, path) for path in move.new_paths}
        carried = [target_ids[p] for p in move.new_paths if owner[p] is move]
        passport = await pool.fetchrow(_PASSPORT, old_id)
        if passport is None:  # pragma: no cover — _resolve already proved it
            raise UnknownArtifact(f"no live artifact at {move.old_path!r}")
        first_target = next(iter(target_ids.values()))

        live_repairs = await pool.fetch(_OPEN_REPAIR_TEXT, old_id)
        for row in live_repairs:
            text = f"{row['action'] or ''}\n{row['red_evidence'] or ''}"
            if move.old_path in text:
                needs_review.append(row["id"])

        if dry_run:
            stamped += len(carried)
            invalidated += 1
            repointed += len(live_repairs)
            continue

        async with pool.acquire() as conn, conn.transaction():
            for target_id in carried:
                await conn.execute(
                    _CARRY,
                    target_id,
                    passport["verified_version"],
                    passport["verified_at"],
                    passport["rot_speed"],
                )
                stamped += 1
            moved = await conn.fetch(_REPOINT, old_id, first_target)
            repointed += len(moved)
            await conn.execute(
                "UPDATE artifacts SET invalid_at = now() WHERE id = $1", old_id
            )
            invalidated += 1

    logger.info(
        "passport_migration_repointed",
        rows=repointed,
        moves=len(moves),
        stamped=stamped,
        dry_run=dry_run,
    )
    return MigrationReport(
        stamped=stamped,
        invalidated=invalidated,
        repairs_repointed=repointed,
        repairs_needing_text_review=tuple(sorted(set(needs_review))),
    )


def load_moves(path: Path) -> tuple[Move, ...]:
    """Read f7b's mapping file — the script never invents one."""
    rows = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        Move(
            old_path=row["old_path"],
            new_paths=tuple(row["new_paths"]),
            dominant=bool(row.get("dominant", False)),
        )
        for row in rows
    )


async def _main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Carry passports through f7b's move")
    parser.add_argument("--mapping", type=Path, required=True)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="actually write; without it the run is a dry run",
    )
    args = parser.parse_args(argv)

    setup_logging(json_logs=False)
    moves = load_moves(args.mapping)
    async with open_selfheal_pool() as pool:
        try:
            report = await migrate_passports(pool, moves, dry_run=not args.apply)
        except (UnknownArtifact, ConflictingClaim):
            # Logged where it is handled; the CLI is the handling site.
            logger.exception("passport_migration_failed", mapping=str(args.mapping))
            return 1
    mode = "APPLIED" if args.apply else "DRY RUN (pass --apply to write)"
    print(
        f"{mode}: stamped={report.stamped} invalidated={report.invalidated} "
        f"repairs_repointed={report.repairs_repointed} "
        f"repairs_needing_text_review={report.repairs_needing_text_review}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(_main()))
