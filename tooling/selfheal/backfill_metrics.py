"""Backfill the metrics baseline from existing session records (design D27.4).

One-shot at f1: the CLI deletes session files past `cleanupPeriodDays` (30 by
default), so the historical window only exists until it ages out. The living
miner is f4's job.

Run: uv run python -m tooling.selfheal.backfill_metrics
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.db.pool import open_selfheal_pool
from tooling.selfheal.miner import SessionStats, mine_session
from tooling.selfheal.store import SelfhealStore

logger = structlog.get_logger(__name__)

_SOURCE = "backfill"
_PROJECTS_DIR = Path.home() / ".claude" / "projects"
# Bot-runtime sessions (ai-surfaces-*) are NOT dev work — excluded by design.
_PROJECT_GLOBS = (
    "-root-clinic-bot",
    "-root-clinic-bot--claude-worktrees-*",
)


def default_project_dirs() -> tuple[Path, ...]:
    """The dev-work record directories: main checkout + its worktrees."""
    found: list[Path] = []
    for pattern in _PROJECT_GLOBS:
        found.extend(p for p in _PROJECTS_DIR.glob(pattern) if p.is_dir())
    return tuple(sorted(set(found)))


async def _write_session(
    store: SelfhealStore, stats: SessionStats, project_dir: Path
) -> int:
    recorded_at = stats.ended_at or datetime.now(UTC)
    meta: dict[str, object] = {
        "stage": stats.stage,
        "session_id": stats.session_id,
        "source": _SOURCE,
        "project_dir": project_dir.name,
    }
    points: list[tuple[str, float | None]] = [
        ("stage_output_tokens", stats.output_tokens),
        ("stage_fresh_input_tokens", stats.fresh_input_tokens),
        ("stage_wall_seconds", stats.wall_seconds),
    ]
    for name, value in points:
        await store.insert_metric(
            scope="session",
            name=name,
            value=value,
            recorded_at=recorded_at,
            meta=meta,
        )
    for skill, count in stats.skill_runs:
        await store.insert_metric(
            scope="session",
            name="skill_run",
            value=count,
            recorded_at=recorded_at,
            meta=meta | {"skill": skill},
        )
    return len(points) + len(stats.skill_runs)


async def backfill(pool: asyncpg.Pool, project_dirs: Sequence[Path]) -> int:
    """Re-mine every session record into metrics; returns rows written."""
    logger.info(
        "metrics_backfill_started",
        run_label="f1-provision",
        dirs=[str(d) for d in project_dirs],
    )
    store = SelfhealStore(pool)
    await store.delete_metrics_by_source(_SOURCE)
    sessions = 0
    rows = 0
    for project_dir in project_dirs:
        for record in sorted(project_dir.glob("*.jsonl")):
            stats = mine_session(record)
            if stats is None:
                continue
            sessions += 1
            rows += await _write_session(store, stats, project_dir)
    logger.info(
        "metrics_backfill_completed",
        run_label="f1-provision",
        sessions=sessions,
        rows=rows,
    )
    return rows


async def _main() -> None:
    setup_logging(json_logs=False)
    dirs = default_project_dirs()
    async with open_selfheal_pool() as pool:
        rows = await backfill(pool, dirs)
    print(f"metric rows written: {rows} from {len(dirs)} project dirs")


if __name__ == "__main__":
    asyncio.run(_main())
