"""Queue read side: probe tiers, readiness split, D22 ordering + batching."""

from __future__ import annotations

import asyncpg
import pytest

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.repair_queue import (
    QueuedRepair,
    batch_by_nonoverlap,
    fetch_open_repairs,
    overlaps,
    parse_probe,
    split_ready,
)
from tooling.selfheal.model import FoundBy, Kind, RepairStatus, World
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore


def _qr(i: int, path: str | None, probe: str | None = "cmd: true") -> QueuedRepair:
    return QueuedRepair(
        repair_id=i,
        artifact_id=i,
        artifact_path=path,
        repair_class="t",
        probe=probe,
        red_evidence="e",
        attempts=0,
        hard=False,
        priority_rank=2,
    )


def test_parse_probe_tiers() -> None:
    fact = parse_probe("cmd: pytest -q")
    opinion = parse_probe("text: wording contradicts X")
    assert fact is not None and fact.tier == "fact"
    assert opinion is not None and opinion.tier == "model_opinion"
    assert parse_probe("just prose") is None
    assert parse_probe(None) is None


@pytest.mark.parametrize(
    ("a", "b", "want"),
    [
        (".claude/rules/x.md", ".claude/rules/x.md", True),
        (".claude/skills/dry", ".claude/skills/dry/SKILL.md", True),
        (".claude/rules/x.md", ".claude/rules/y.md", False),
        (".claude/skills/dry", ".claude/skills/dry-two", False),
    ],
)
def test_overlaps(a: str, b: str, want: bool) -> None:
    assert overlaps(a, b) is want


def test_split_ready_skips_unparseable_and_pathless() -> None:
    ready, skipped = split_ready(
        (_qr(1, "a.md"), _qr(2, None), _qr(3, "b.md", probe="prose"))
    )
    assert [r.repair_id for r in ready] == [1]
    assert [r.repair_id for r in skipped] == [2, 3]


def test_batch_by_nonoverlap_splits_same_artifact() -> None:
    rs = (_qr(1, "s/dry"), _qr(2, "s/dry/SKILL.md"), _qr(3, "r/x.md"))
    batches = batch_by_nonoverlap(rs, max_parallel=4)
    assert [[r.repair_id for r in b] for b in batches] == [[1, 3], [2]]


def test_batch_respects_max_parallel() -> None:
    rs = tuple(_qr(i, f"f{i}.md") for i in range(1, 7))
    batches = batch_by_nonoverlap(rs, max_parallel=4)
    assert [len(b) for b in batches] == [4, 2]


async def test_fetch_open_repairs_orders_by_priority(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
        ArtifactSeed(path="x.md", world=World.DEV, kind=Kind.RULE)
    )
    r_plain = await store.insert_repair_seed(
        RepairSeed(
            seed_key="q-1",
            found_by=FoundBy.CHECKER,
            repair_class="t",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path="x.md",
            probe="cmd: true",
            action="fix the thing",
        )
    )
    r_urgent = await store.insert_repair_seed(
        RepairSeed(
            seed_key="q-2",
            found_by=FoundBy.CHECKER,
            repair_class="t",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path="x.md",
            probe="cmd: true",
            action="fix the thing",
            meta={"priority": "urgent", "hard": "true"},
        )
    )
    assert r_plain is not None and r_urgent is not None
    out = await fetch_open_repairs(selfheal_pool, limit=10)
    ids = [r.repair_id for r in out]
    assert ids.index(r_urgent) < ids.index(r_plain)
    urgent = next(r for r in out if r.repair_id == r_urgent)
    assert urgent.hard is True and urgent.priority_rank == 0
    assert urgent.artifact_path == "x.md"
    plain = next(r for r in out if r.repair_id == r_plain)
    assert plain.hard is False and plain.priority_rank == 2
