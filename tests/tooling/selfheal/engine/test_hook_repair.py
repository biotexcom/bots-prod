"""The hook belts' failure honesty — a failed revert must never read as clean.

The two belts (`battery_admits` / `settle_landed_hook`) exist because a hook
repair can disable the machinery judging every other repair. The one failure
neither belt caught at Execute: the battery says red AND `git revert` itself
fails — the broken commit stays LIVE on master while the row said `reverted`.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import asyncpg
import pytest

from tests.tooling.selfheal.conftest import run_git as _run_git
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine import hook_repair as hook_repair_mod
from tooling.selfheal.engine.batteries import BatteryEntry, BatteryResult
from tooling.selfheal.engine.conductor import ConductorConfig, _RunContext, _Tally
from tooling.selfheal.engine.repair_queue import QueuedRepair
from tooling.selfheal.engine.shadow import AdmitResult
from tooling.selfheal.engine.shadow_bundle import read_manifest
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
    selfheal_pool: asyncpg.Pool,
    tmp_path: Path,
    *,
    manifest: dict[str, BatteryEntry] | None = None,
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
        # `battery_admits` and `shadow_lane_repair` read the run's ONE
        # manifest from here, never from disk.
        shadow_manifest=manifest or {},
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
    context, repair_id = await _seeded_context(
        selfheal_pool,
        tmp_path,
        manifest={_HOOK: BatteryEntry(hook_path=_HOOK, battery="b.sh", scenarios=1)},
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


# --- the shadow reroute (selfheal-hook-shadow T11) ---------------------------


def _manifest(*, shadow: bool) -> dict[str, BatteryEntry]:
    return {
        _HOOK: BatteryEntry(hook_path=_HOOK, battery="b.sh", scenarios=1, shadow=shadow)
    }


async def test_battery_admits_judges_the_overlay_for_a_shadow_lane_hook(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On the shadow lane the deliverable is the BUNDLE, so the pre-merge
    battery must judge the candidate overlaid at its live name — judging the
    bare worktree would judge the untouched old hook and pass anything."""
    context, _ = await _seeded_context(
        selfheal_pool, tmp_path, manifest=_manifest(shadow=True)
    )
    seen: dict[str, object] = {}
    monkeypatch.setattr(
        hook_repair_mod,
        "admit_candidate",
        lambda *, repo_root, hook_path: (
            seen.update(repo_root=repo_root, hook_path=hook_path)
            or AdmitResult(ok=True, reason="")
        ),
    )

    admitted = await hook_repair_mod.battery_admits(
        context, _queued(1), 1, tmp_path / "wt"
    )

    assert admitted is True
    assert seen["hook_path"] == _HOOK
    assert seen["repo_root"] == tmp_path / "wt"


async def test_battery_admits_is_unchanged_for_a_shadow_false_hook(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C2: a hook the manifest does not flag keeps today's flow, byte for byte
    — `judge_hook_change` against the bare worktree, no overlay in sight."""
    context, _ = await _seeded_context(
        selfheal_pool, tmp_path, manifest=_manifest(shadow=False)
    )
    seen: dict[str, object] = {}

    def _judge(
        *, repo_root: Path, entry: BatteryEntry, worktree: Path
    ) -> tuple[str, str]:
        seen["worktree"] = worktree
        return "green", "ALL PASS"

    monkeypatch.setattr(hook_repair_mod, "judge_hook_change", _judge)
    monkeypatch.setattr(
        hook_repair_mod,
        "admit_candidate",
        lambda **_: pytest.fail("a shadow:false hook must never reach admit"),
    )

    admitted = await hook_repair_mod.battery_admits(
        context, _queued(1), 1, tmp_path / "wt"
    )

    assert admitted is True
    assert seen["worktree"] == tmp_path / "wt"


async def test_a_shadow_lane_diff_touching_the_live_hook_is_refused(
    tmp_path: Path,
) -> None:
    """Invariant I5, mechanical: on this lane the live hook is written ONLY by
    the conductor's enforce swap, weeks later. A fixer diff that touches it is
    refused before anything merges — no prompt wording can be relied on here."""
    offenders = hook_repair_mod.refuse_live_hook_edit(
        (".claude/hooks/x.sh", ".claude/hooks/shadows/x/x.sh", "tests/x.py"),
        hook_path=_HOOK,
    )

    assert offenders == (".claude/hooks/x.sh",)


def test_a_shadow_lane_diff_of_only_the_bundle_is_accepted() -> None:
    """Non-vacuity: the CORRECT shape of a shadow-lane diff passes."""
    assert (
        hook_repair_mod.refuse_live_hook_edit(
            (".claude/hooks/shadows/x/x.sh", "tooling/selfheal/batteries/b.sh"),
            hook_path=_HOOK,
        )
        == ()
    )


async def test_the_conductor_stamps_old_sha_and_installed_at_after_the_merge(
    selfheal_pool: asyncpg.Pool, git_sandbox: Path
) -> None:
    """Invariant I6/C13: the fixer writes stage + repair_id + declarations and
    NOTHING else. `old_sha` is what the enforce swap checks the live hook
    against weeks later — a fixer-supplied value would let a candidate install
    itself over a hook it never saw — and `stage_since` starts equal to
    `installed_at`, so the first rung's clock starts at the install."""
    hooks = git_sandbox / ".claude/hooks"
    (hooks / "shadows/x").mkdir(parents=True)
    (hooks / "x.sh").write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    (hooks / "shadows/x/x.sh").write_text("#!/bin/bash\nexit 2\n", encoding="utf-8")
    (hooks / "shadows/x/shadow.json").write_text(
        '{"stage": "shadow", "repair_id": 457, "expected_divergences": []}',
        encoding="utf-8",
    )
    context, repair_id = await _seeded_context(selfheal_pool, git_sandbox)
    before = read_manifest(hooks / "shadows/x")
    assert (before.old_sha, before.installed_at, before.stage_since) == (
        None,
        None,
        None,
    )

    stamped = await hook_repair_mod.stamp_shadow_install(
        context, _queued(repair_id), "deadbeef"
    )

    assert stamped is True
    after = read_manifest(hooks / "shadows/x")
    assert after.old_sha == hashlib.sha256((hooks / "x.sh").read_bytes()).hexdigest()
    assert after.installed_at is not None
    assert after.stage_since == after.installed_at
    # ...and it is COMMITTED, not left dirty for the next session to trip over
    assert "shadow.json" not in _run_git(git_sandbox, "status", "--porcelain")


async def test_a_stamp_on_an_unreadable_bundle_is_reported_not_raised(
    selfheal_pool: asyncpg.Pool, git_sandbox: Path
) -> None:
    """A malformed shadow.json must not crash the merge path — the row is
    already landed by then, and a raise here would lose the whole run."""
    (git_sandbox / ".claude/hooks/shadows/x").mkdir(parents=True)
    (git_sandbox / ".claude/hooks/shadows/x/shadow.json").write_text(
        "{ not json", encoding="utf-8"
    )
    context, repair_id = await _seeded_context(selfheal_pool, git_sandbox)

    assert (
        await hook_repair_mod.stamp_shadow_install(
            context, _queued(repair_id), "deadbeef"
        )
        is False
    )


async def test_a_battery_red_becomes_the_next_attempts_rejection_reason(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Run 78, repair 791: the battery refused attempt 1 and stored its tag and
    output tail — but no `verdict_reason`, which is the ONE field the attempt
    loop carries forward. Attempt 2 therefore ran blind against a mechanical
    refusal that had already said exactly what was wrong, and re-shipped it.

    A refusal is only feedback if the next worker is shown it: the battery's
    own words become the rejection reason, exactly like a verifier's.
    """
    context, repair_id = await _seeded_context(
        selfheal_pool,
        tmp_path,
        manifest={_HOOK: BatteryEntry(hook_path=_HOOK, battery="b.sh", scenarios=1)},
    )
    monkeypatch.setattr(
        hook_repair_mod,
        "judge_hook_change",
        lambda *, repo_root, entry, worktree: (
            "battery_red",
            "scenario 4: the tag pin never fired",
        ),
    )

    admitted = await hook_repair_mod.battery_admits(
        context, _queued(repair_id), 1, tmp_path
    )

    assert admitted is False
    row = await selfheal_pool.fetchrow(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    reason = row["meta"]["verdict_reason"]
    assert "battery_red" in reason
    assert "the tag pin never fired" in reason


async def test_the_battery_refusal_rides_the_attempt_outcome_too(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The DB row helps the NEXT run; attempt 2 of THIS run reads the outcome.

    The queue snapshot was taken before attempt 1, so a reason written only to
    the row never reaches the second launch of the same run — the loop carries
    `outcome.verdict_reason`. The refusal must ride both.
    """
    context, repair_id = await _seeded_context(
        selfheal_pool,
        tmp_path,
        manifest={_HOOK: BatteryEntry(hook_path=_HOOK, battery="b.sh", scenarios=1)},
    )
    monkeypatch.setattr(
        hook_repair_mod,
        "judge_hook_change",
        lambda *, repo_root, entry, worktree: ("battery_red", "scenario 4 fell over"),
    )

    refusal = await hook_repair_mod.battery_refusal(
        context, _queued(repair_id), 1, tmp_path
    )

    assert refusal is not None
    assert "scenario 4 fell over" in refusal
