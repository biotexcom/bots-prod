"""One-shot: move the markdown observation accumulator into the DB (§I).

The accumulator died at ф4 — its OPEN rows (⏳ and 📌) became proposal repair
rows so nothing was lost, and sessions journal new ones through
`tooling/selfheal/journal.py` from here on. Resolved (✅) rows were NOT
migrated: git log is their archive. Ran live 2026-07-22, 59 rows.

The source path is a REQUIRED argument: the file it was written for is gone,
so there is no default left to point at.

Rerunning is safe — `meta.seed_key` is a partial-unique index.

Run: uv run python -m tooling.selfheal.migrate_observations <path>
"""

from __future__ import annotations

import asyncio
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.db.pool import open_selfheal_pool
from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.store import RepairSeed, SelfhealStore

logger = structlog.get_logger(__name__)

#: Only UNRESOLVED rows carry forward; ✅ is history and stays in git log.
OPEN_MARKS = ("⏳", "📌")

_SEEN = re.compile(r"seen:(\d+)")
_COLUMNS = 6


@dataclass(frozen=True, slots=True)
class Observation:
    """One accumulator row, as the markdown table recorded it."""

    mark: str
    date: str
    context: str
    trigger: str
    text: str
    resolution: str


def parse_log(markdown: str) -> tuple[Observation, ...]:
    """Read every OPEN row of the `## Log` table; tolerant of pipes in prose."""
    found: list[Observation] = []
    for line in markdown.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.split("|")[1:-1]]
        if len(cells) < _COLUMNS or cells[0] not in OPEN_MARKS:
            continue
        if len(cells) > _COLUMNS:
            # a pipe inside the observation prose — glue the middle back
            overflow = len(cells) - _COLUMNS
            cells = [
                *cells[:4],
                " | ".join(cells[4 : 5 + overflow]),
                cells[-1],
            ]
        found.append(
            Observation(
                mark=cells[0],
                date=cells[1],
                context=cells[2],
                trigger=cells[3],
                text=cells[4],
                resolution=cells[5],
            )
        )
    return tuple(found)


def build_seed(observation: Observation, index: int) -> RepairSeed:
    """Shape one migrated row; the seed key makes the migration rerunnable."""
    meta: dict[str, object] = {
        "migrated_from": "markdown accumulator (ф4)",
        "observed_at": observation.date,
        "context": observation.context,
        "trigger": observation.trigger,
    }
    seen = _SEEN.search(observation.resolution)
    if seen is not None:
        meta["seen"] = int(seen.group(1))
    return RepairSeed(
        seed_key=f"obs-md-{observation.date}-{index}",
        found_by=FoundBy.SELF_REVIEW,
        repair_class=observation.trigger,
        red_evidence=observation.text,
        status=RepairStatus.PROPOSAL,
        meta=meta,
    )


async def migrate_observations(pool: asyncpg.Pool, source: Path) -> int:
    """Seed every open observation as a proposal row; return how many landed."""
    try:
        markdown = source.read_text(encoding="utf-8")
    except OSError as exc:
        logger.warning(
            "observations_source_unreadable", path=str(source), error=str(exc)
        )
        return 0
    observations = parse_log(markdown)
    store = SelfhealStore(pool)
    inserted = 0
    for index, observation in enumerate(observations):
        if await store.insert_repair_seed(build_seed(observation, index)) is not None:
            inserted += 1
    logger.info(
        "observations_migrated",
        inserted=inserted,
        found=len(observations),
        source=str(source),
    )
    return inserted


async def _main() -> None:
    setup_logging(json_logs=False)
    if len(sys.argv) < 2:
        raise SystemExit(
            "usage: python -m tooling.selfheal.migrate_observations <path>"
        )
    source = Path(sys.argv[1])
    async with open_selfheal_pool() as pool:
        await run_selfheal_migrations(pool)
        inserted = await migrate_observations(pool, source)
    print(f"observations migrated: {inserted}")


if __name__ == "__main__":
    asyncio.run(_main())
