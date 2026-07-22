"""Queue read side + D22 batching.

Leases: an OPEN row per artifact; two overlapping paths never run
concurrently (M2/M4). Reads query the pool directly; every WRITE stays in
SelfhealStore (the sanitize choke point, D29-C2).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import asyncpg

_PRIORITY_RANK = {"urgent": 0, "quick": 1}

_FETCH_OPEN = """\
SELECT r.id, r.artifact_id, a.path AS artifact_path, r.repair_class,
       r.probe, r.red_evidence, r.attempts, r.meta
FROM repairs r LEFT JOIN artifacts a ON a.id = r.artifact_id
WHERE r.status = 'open'
ORDER BY CASE r.meta ->> 'priority' WHEN 'urgent' THEN 0
         WHEN 'quick' THEN 1 ELSE 2 END, r.found_at
LIMIT $1
"""


@dataclass(frozen=True, slots=True)
class QueuedRepair:
    """One open repair row as the conductor plans it."""

    repair_id: int
    artifact_id: int | None
    artifact_path: str | None
    repair_class: str | None
    probe: str | None
    red_evidence: str | None
    attempts: int
    hard: bool
    priority_rank: int


@dataclass(frozen=True, slots=True)
class ProbeSpec:
    """A parsed probe: its evidence tier plus the bare command/description."""

    tier: Literal["fact", "model_opinion"]
    body: str


def parse_probe(probe: str | None) -> ProbeSpec | None:
    """Read the probe convention; None when the shape is unparseable."""
    if probe is None:
        return None
    if probe.startswith("cmd: "):
        return ProbeSpec(tier="fact", body=probe.removeprefix("cmd: ").strip())
    if probe.startswith("text: "):
        return ProbeSpec(
            tier="model_opinion", body=probe.removeprefix("text: ").strip()
        )
    return None


async def fetch_open_repairs(
    pool: asyncpg.Pool, *, limit: int
) -> tuple[QueuedRepair, ...]:
    """Read the open queue in D22 order (urgent, then quick, then age)."""
    rows = await pool.fetch(_FETCH_OPEN, limit)
    out: list[QueuedRepair] = []
    for row in rows:
        meta = row["meta"] or {}
        priority = meta.get("priority")
        out.append(
            QueuedRepair(
                repair_id=row["id"],
                artifact_id=row["artifact_id"],
                artifact_path=row["artifact_path"],
                repair_class=row["repair_class"],
                probe=row["probe"],
                red_evidence=row["red_evidence"],
                attempts=row["attempts"],
                # Tolerant read: producers have written both the string
                # "true" and a JSON boolean; either must count as hard.
                hard=str(meta.get("hard")).lower() == "true",
                priority_rank=(
                    _PRIORITY_RANK.get(priority, 2) if isinstance(priority, str) else 2
                ),
            )
        )
    return tuple(out)


def split_ready(
    repairs: tuple[QueuedRepair, ...],
) -> tuple[tuple[QueuedRepair, ...], tuple[QueuedRepair, ...]]:
    """Split into (launchable, skipped) — skipped is the honest remainder."""
    ready: list[QueuedRepair] = []
    skipped: list[QueuedRepair] = []
    for repair in repairs:
        launchable = (
            repair.artifact_path is not None and parse_probe(repair.probe) is not None
        )
        (ready if launchable else skipped).append(repair)
    return tuple(ready), tuple(skipped)


def overlaps(a: str, b: str) -> bool:
    """True when two declared paths are the same file or nested."""
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def batch_by_nonoverlap(
    repairs: tuple[QueuedRepair, ...], *, max_parallel: int
) -> list[list[QueuedRepair]]:
    """Greedy packing: no batch holds two overlapping paths (D22 leases)."""
    batches: list[list[QueuedRepair]] = []
    for repair in repairs:
        placed = False
        for batch in batches:
            path = repair.artifact_path or ""
            clash = any(overlaps(path, r.artifact_path or "") for r in batch)
            if len(batch) < max_parallel and not clash:
                batch.append(repair)
                placed = True
                break
        if not placed:
            batches.append([repair])
    return batches
