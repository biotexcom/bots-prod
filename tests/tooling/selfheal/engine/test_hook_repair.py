"""The hook belts' failure honesty — a failed revert must never read as clean.

The two belts (`battery_admits` / `settle_landed_hook`) exist because a hook
repair can disable the machinery judging every other repair. The one failure
neither belt caught at Execute: the battery says red AND `git revert` itself
fails — the broken commit stays LIVE on master while the row said `reverted`.
"""

from __future__ import annotations

from pathlib import Path

import asyncpg
import pytest

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine import hook_repair as hook_repair_mod
from tooling.selfheal.engine.batteries import BatteryEntry, BatteryResult
from tooling.selfheal.engine.conductor import ConductorConfig, _RunContext, _Tally
from tooling.selfheal.engine.repair_queue import QueuedRepair
from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.store import RepairSeed, SelfhealStore

_HOOK = ".claude/hooks/x.sh"


def _queued(repair_id: int) -> QueuedRepair:
    return QueuedRepair(
        repair_id=repair_id,
        artifact_id=None,
        artifact_path=_HOOK,
        repair_class="hook_fix",
        probe="cmd: true",
        red_evidence="e",
        attempts=0,
        hard=False,
        priority_rank=2,
        kind="hook",
        world="dev",
        has_battery=True,
    )


async def _seeded_context(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> tuple[_RunContext, int]:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await selfheal_pool.execute(
        "INSERT INTO artifacts (path, world, kind) VALUES ($1, 'dev', 'hook')",
        _HOOK,
    )
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key="hook-belt-test",
            found_by=FoundBy.CHECKER,
            repair_class="hook_fix",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path=_HOOK,
            probe="cmd: true",
            action="fix the hook",
        )
    )
    assert repair_id is not None
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=_Tally(),
        decoy_ids=frozenset(),
    )
    return context, repair_id


def _stub_battery(
    monkeypatch: pytest.MonkeyPatch, *, output: str, reverted: bool
) -> None:
    monkeypatch.setattr(
        hook_repair_mod,
        "load_manifest",
        lambda root: {
            _HOOK: BatteryEntry(hook_path=_HOOK, battery="b.sh", scenarios=1)
        },
    )
    monkeypatch.setattr(
        hook_repair_mod,
        "run_battery",
        lambda *, repo_root, entry, hooks_dir: BatteryResult(
            status="red", exit_code=1, output=output
        ),
    )
    monkeypatch.setattr(hook_repair_mod, "revert_commit", lambda root, sha: reverted)


async def test_a_failed_revert_is_never_recorded_as_reverted(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Red battery + failed `git revert` => escalation, not a clean 'reverted'."""
    context, repair_id = await _seeded_context(selfheal_pool, tmp_path)
    _stub_battery(monkeypatch, output="scenario 3 blew up", reverted=False)

    outcome = await hook_repair_mod.settle_landed_hook(
        context, _queued(repair_id), "deadbeef"
    )

    assert outcome == "revert_failed"
    row = await selfheal_pool.fetchrow(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["meta"]["revert_failed"] is True
    assert row["meta"]["revert_reason"] == "battery_red"
    assert "blew up" in row["meta"]["battery_output_tail"]
    escalation = await selfheal_pool.fetchrow(
        "SELECT status, red_evidence, meta FROM repairs "
        "WHERE repair_class = 'hook_revert_failed'"
    )
    assert escalation is not None
    assert escalation["status"] == "open"
    assert "deadbeef" in escalation["red_evidence"]
    # "urgent" is the queue's rank-0 vocabulary — the word must be mechanism
    assert escalation["meta"]["priority"] == "urgent"


async def test_a_clean_revert_still_reads_as_reverted(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    context, repair_id = await _seeded_context(selfheal_pool, tmp_path)
    _stub_battery(monkeypatch, output="scenario 1 failed", reverted=True)

    outcome = await hook_repair_mod.settle_landed_hook(
        context, _queued(repair_id), "deadbeef"
    )

    assert outcome == "reverted"
    row = await selfheal_pool.fetchrow(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert "revert_failed" not in row["meta"]
    assert "failed" in row["meta"]["battery_output_tail"]
    assert (
        await selfheal_pool.fetchval(
            "SELECT count(*) FROM repairs WHERE repair_class = 'hook_revert_failed'"
        )
        == 0
    )


async def test_battery_admits_records_the_output_tail(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pre-merge red keeps WHICH scenario failed, not just the bare tag."""
    context, repair_id = await _seeded_context(selfheal_pool, tmp_path)
    monkeypatch.setattr(
        hook_repair_mod,
        "load_manifest",
        lambda root: {
            _HOOK: BatteryEntry(hook_path=_HOOK, battery="b.sh", scenarios=1)
        },
    )
    monkeypatch.setattr(
        hook_repair_mod,
        "judge_hook_change",
        lambda *, repo_root, entry, worktree: ("battery_red", "scenario 2 said no"),
    )

    admitted = await hook_repair_mod.battery_admits(
        context, _queued(repair_id), 1, tmp_path
    )

    assert admitted is False
    row = await selfheal_pool.fetchrow(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["meta"]["battery_verdict"] == "battery_red"
    assert "said no" in row["meta"]["battery_output_tail"]
