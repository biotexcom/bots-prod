"""The Saturday works leg (ф4) — the three LLM legs and their ingest verbs.

Extracted from `conductor.py` so the runtime module keeps headroom under the
1000-line cap. Nothing here decides anything: the works are unprivileged
readers of foreign text, and the conductor still holds every DB right and
moves their sanitized output mechanically (C2 split).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import asyncpg
import structlog

from tooling.selfheal.engine.claude_proc import run_claude
from tooling.selfheal.engine.launchers import (
    build_checkup_launch,
    build_mock_sync_launch,
    build_retro_launch,
    parse_json_result,
)
from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.store import RepairSeed, SelfhealStore

if TYPE_CHECKING:  # conductor imports THIS module — the arrow points one way.
    from tooling.selfheal.engine.conductor import ConductorConfig, _Tally

logger = structlog.get_logger(__name__)

# Proposal rows the retro reasons over, and the stage medians that tell it
# where the time actually goes.
_DIGEST_ROWS = """\
SELECT id, repair_class, red_evidence FROM repairs
WHERE status = 'proposal' ORDER BY id
"""

_DIGEST_MEDIANS = """\
SELECT meta ->> 'stage' AS stage, name,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY value) AS median
FROM metrics
WHERE scope = 'session' AND value IS NOT NULL AND meta ? 'stage'
GROUP BY 1, 2 ORDER BY 1, 2
"""

_DIGEST_MAX_ROWS = 100
_DIGEST_MAX_CHARS = 500


def build_retro_digest(
    rows: Sequence[asyncpg.Record], medians: Sequence[asyncpg.Record]
) -> str:
    """Render the retro's inputs, truncating HONESTLY (never silently)."""
    lines: list[str] = ["OBSERVATIONS (id | class | evidence):"]
    for row in rows[:_DIGEST_MAX_ROWS]:
        evidence = (row["red_evidence"] or "")[:_DIGEST_MAX_CHARS]
        lines.append(f"{row['id']} | {row['repair_class']} | {evidence}")
    if len(rows) > _DIGEST_MAX_ROWS:
        lines.append(f"... and {len(rows) - _DIGEST_MAX_ROWS} more rows")
    if not rows:
        lines.append("(none)")

    lines.append("")
    lines.append("STAGE MEDIANS (stage | metric | median):")
    for row in medians:
        lines.append(f"{row['stage']} | {row['name']} | {row['median']}")
    if not medians:
        lines.append("(none)")
    return "\n".join(lines)


async def ingest_retro(
    store: SelfhealStore, items: list[dict[str, object]], run_id: int
) -> int:
    """Retro proposals become PROPOSAL rows — the owner's queue, not edits."""
    written = 0
    for index, item in enumerate(items):
        evidence = f"{item.get('title', 'untitled')}: {item.get('proposal', '')}"
        inserted = await store.insert_repair_seed(
            RepairSeed(
                seed_key=f"retro-{run_id}-{index}",
                found_by=FoundBy.SELF_REVIEW,
                repair_class="retro_proposal",
                red_evidence=evidence,
                status=RepairStatus.PROPOSAL,
                meta={
                    "run_id": run_id,
                    "dimension": item.get("dimension"),
                    "evidence_ids": item.get("evidence_ids"),
                },
            )
        )
        if inserted is not None:
            written += 1
    return written


async def ingest_mock_sync(
    store: SelfhealStore, items: list[dict[str, object]], run_id: int
) -> int:
    """Mock-drift findings become proposal rows; the agent never edits mocks."""
    written = 0
    for index, item in enumerate(items):
        evidence = (
            f"{item.get('kind', 'mock drift')}: {item.get('detail', '')} "
            f"({item.get('file', 'unknown file')})"
        )
        inserted = await store.insert_repair_seed(
            RepairSeed(
                seed_key=f"mocksync-{run_id}-{index}",
                found_by=FoundBy.CHECKER,
                repair_class="mock_drift",
                red_evidence=evidence,
                status=RepairStatus.PROPOSAL,
                meta={"run_id": run_id, "file": item.get("file")},
            )
        )
        if inserted is not None:
            written += 1
    return written


async def ingest_checkup(
    store: SelfhealStore, items: list[dict[str, object]], run_id: int
) -> int:
    """`/checkup` is the SECOND unused-signal: metrics only, no proposals."""
    now = datetime.now(UTC)
    for item in items:
        await store.insert_metric(
            scope="artifact",
            name="checkup_unused",
            value=1,
            recorded_at=now,
            meta={
                "source": "checkup",
                "run_id": run_id,
                "artifact": item.get("artifact"),
                "signal": item.get("signal"),
            },
        )
    return len(items)


async def run_works(
    config: ConductorConfig,
    store: SelfhealStore,
    pool: asyncpg.Pool,
    run_id: int,
    tally: _Tally,
) -> None:
    """Run the three Saturday works; each failure DEGRADES, never kills the run.

    The works are unprivileged readers of foreign text; the conductor holds
    the DB rights and moves their sanitized output mechanically (C2 split).
    """
    digest = build_retro_digest(
        await pool.fetch(_DIGEST_ROWS), await pool.fetch(_DIGEST_MEDIANS)
    )
    legs = (
        (
            "retro",
            build_retro_launch(
                digest, repo_root=config.repo_root, limits=config.limits
            ),
            ingest_retro,
        ),
        (
            "mock_sync",
            build_mock_sync_launch(repo_root=config.repo_root, limits=config.limits),
            ingest_mock_sync,
        ),
        (
            "checkup",
            build_checkup_launch(repo_root=config.repo_root, limits=config.limits),
            ingest_checkup,
        ),
    )
    for name, launch, ingest in legs:
        logger.info("work_started", work=name)
        outcome = await run_claude(launch, claude_bin=config.claude_bin)
        # Works spend is recorded ON TOP of the repair budget (split
        # accounting): it is visible, but it never eats Saturday's capacity.
        tally.works_cost_usd += outcome.cost_usd
        tally.works_tokens += outcome.tokens
        if outcome.session_id is not None:
            # Persistence, not auto-resume: the owner can `claude -p -r <id>`.
            await store.merge_run_meta(
                run_id, {f"{name}_session_id": outcome.session_id}
            )
        if not outcome.ok:
            logger.warning("work_failed", work=name, error=outcome.error)
            continue
        written = await ingest(store, parse_json_result(outcome.result_text), run_id)
        logger.info(
            "work_completed",
            work=name,
            written=written,
            cost_usd=outcome.cost_usd,
        )
