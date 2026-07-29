"""The hook-class repair's own two belts (design §4.6).

A hook is the one artifact kind whose repair can disable the machinery that
judges every other repair, so it carries gates nothing else does:

- BEFORE the verifier — `battery_admits`: the declared hook's battery, run
  from MASTER's files against the worktree's hooks, must return green. A
  non-green verdict fails the attempt without merging, so a pre-merge red is
  a DISCARD and there is nothing to roll back.
- AFTER the merge — `settle_landed_hook`: the same battery runs once more,
  this time against the INSTALLED hooks, because what landed is what the next
  session will actually execute. Red or error reverts the commit; green
  re-stamps the owner-config manifest.

Extracted from `conductor.py` to keep it under the 1000-line cap; the
conductor still owns every decision about WHEN these run.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Literal

import structlog

from tooling.selfheal.engine.batteries import (
    BatteryEntry,
    BatteryVerdict,
    battery_for_hook,
    judge_hook_change,
    load_manifest,
    run_battery,
)
from tooling.selfheal.engine.repair_queue import QueuedRepair
from tooling.selfheal.engine.worktrees import restamp_config_manifest, revert_commit
from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.store import AttemptResult, RepairSeed

if TYPE_CHECKING:  # conductor imports THIS module — the arrow points one way.
    from pathlib import Path

    from tooling.selfheal.engine.conductor import _RunContext

logger = structlog.get_logger(__name__)

#: What actually happened to a LANDED hook: it stood (green), it was cleanly
#: reverted, or the revert itself FAILED and the broken commit is still live —
#: three distinct truths the row must never conflate (a failed revert recorded
#: as `reverted` is the DB lying about master).
SettleOutcome = Literal["stood", "reverted", "revert_failed"]

#: How much battery stdout+stderr the row keeps — enough to name the failing
#: scenario without archiving the whole transcript.
_OUTPUT_TAIL = 1500


async def battery_admits(
    context: _RunContext, repair: QueuedRepair, attempt: int, worktree: Path
) -> bool:
    """A hook change faces MASTER's battery before the verifier ever sees it.

    Only `kind='hook'` is gated: for every other kind the battery protocol has
    nothing to judge. A non-green verdict fails the attempt WITHOUT merging,
    so there is nothing to revert — a pre-merge red is a discard, not a
    rollback.
    """
    if repair.kind != "hook":
        return True
    config = context.config
    entry = await _entry_for(context, repair)
    if entry is None:
        # split_ready already refuses a batteryless hook; this is the belt.
        logger.warning("repair_skipped_no_battery", repair_id=repair.repair_id)
        return False

    logger.info("battery_started", repair_id=repair.repair_id, battery=entry.battery)
    verdict, output = await asyncio.to_thread(
        judge_hook_change,
        repo_root=config.repo_root,
        entry=entry,
        worktree=worktree,
    )
    logger.info(
        "battery_completed",
        repair_id=repair.repair_id,
        battery=entry.battery,
        verdict=verdict,
        run_id=context.run_id,
    )
    if verdict == "green":
        return True

    await context.store.record_attempt_result(
        repair.repair_id,
        AttemptResult(
            attempts=attempt,
            status="open",
            run_id=context.run_id,
            tokens=0,
            cost_usd=0.0,
            verdict="red",
        ),
    )
    await context.store.merge_repair_meta(
        repair.repair_id,
        # The tail names WHICH scenario failed — the bare tag alone left a
        # red undiagnosable once the worktree was gone.
        {"battery_verdict": verdict, "battery_output_tail": output[-_OUTPUT_TAIL:]},
    )
    if verdict == "battery_infra_red":
        await open_battery_infra_finding(context, entry, output)
    return False


async def settle_landed_hook(
    context: _RunContext, repair: QueuedRepair, commit_sha: str
) -> SettleOutcome:
    """Re-judge a LANDED hook against the installed set; revert on red.

    The pre-merge battery judged the change inside a worktree. This one judges
    what actually landed, which is what every later session will execute — a
    cherry-pick onto a moved master can produce a tree neither side tested.
    Red or error reverts; green re-stamps `.claude/approved-config.sha256`,
    because the owner-config sha lock covers every hook file and would
    otherwise go stale behind the machine (plan C2, owner-confirmed).

    Returns what actually happened. When `git revert` ITSELF fails (a
    conflict), it says so: the broken commit is still LIVE on master — an
    urgent open finding, never a quiet `reverted` row.
    """
    if repair.kind != "hook":
        return "stood"
    entry = await _entry_for(context, repair)
    if entry is None:  # pragma: no cover — battery_admits already refused
        return "stood"

    result = await asyncio.to_thread(
        run_battery,
        repo_root=context.config.repo_root,
        entry=entry,
        hooks_dir=context.config.repo_root / ".claude/hooks",
    )
    if result.status == "green":
        await _restamp(context, repair, entry)
        return "stood"

    verdict: BatteryVerdict = (
        "battery_red" if result.status == "red" else "battery_error"
    )
    reverted = await asyncio.to_thread(
        revert_commit, context.config.repo_root, commit_sha
    )
    logger.warning(
        "repair_reverted_post_merge",
        repair_id=repair.repair_id,
        run_id=context.run_id,
        battery=entry.battery,
        revert_reason=verdict,
        reverted=reverted,
    )
    meta: dict[str, object] = {
        # DISTINCT from an owner veto, so breaker analytics never conflate a
        # flaky judge, a bad fix and a human decision.
        "revert_reason": verdict,
        "reverted_commit": commit_sha,
        "battery_output_tail": result.output[-_OUTPUT_TAIL:],
    }
    if reverted:
        await context.store.merge_repair_meta(repair.repair_id, meta)
        return "reverted"

    logger.error(
        "repair_revert_failed",
        repair_id=repair.repair_id,
        run_id=context.run_id,
        commit_sha=commit_sha,
    )
    await context.store.merge_repair_meta(
        repair.repair_id, {**meta, "revert_failed": True}
    )
    await _open_revert_failed_finding(context, entry, commit_sha)
    return "revert_failed"


async def _entry_for(context: _RunContext, repair: QueuedRepair) -> BatteryEntry | None:
    manifest = await asyncio.to_thread(load_manifest, context.config.repo_root)
    return battery_for_hook(manifest, repair.artifact_path)


async def _restamp(
    context: _RunContext, repair: QueuedRepair, entry: BatteryEntry
) -> None:
    """The CONDUCTOR re-stamps — never the fixer, which cannot reach the file."""
    sha = await asyncio.to_thread(
        restamp_config_manifest, context.config.repo_root, repair.repair_id
    )
    if sha is not None:
        logger.info(
            "config_manifest_restamped",
            repair_id=repair.repair_id,
            run_id=context.run_id,
            battery=entry.battery,
            commit_sha=sha,
        )


async def _open_revert_failed_finding(
    context: _RunContext, entry: BatteryEntry, commit_sha: str
) -> None:
    """A red hook commit is LIVE on master and the machine could not undo it."""
    await context.store.insert_repair_seed(
        RepairSeed(
            seed_key=f"hook-revert-failed-{commit_sha}",
            found_by=FoundBy.CHECKER,
            repair_class="hook_revert_failed",
            red_evidence=(
                f"Commit {commit_sha} landed a hook change that {entry.battery} "
                f"judges red, and `git revert` FAILED (conflict) — the broken "
                f"hook is live on master until someone reverts it by hand."
            ),
            status=RepairStatus.OPEN,
            artifact_path=entry.hook_path,
            probe=f"cmd: bash tooling/selfheal/batteries/{entry.battery}",
            action=(
                f"Revert commit {commit_sha} by hand (resolve the conflict), "
                f"then rerun {entry.battery} against the installed hooks."
            ),
            # "urgent" is the queue's own vocabulary (repair_queue rank 0):
            # a broken hook LIVE on master outranks every ordinary repair.
            meta={
                "run_id": context.run_id,
                "live_commit": commit_sha,
                "priority": "urgent",
            },
        )
    )


async def open_battery_infra_finding(
    context: _RunContext, entry: BatteryEntry, output: str
) -> None:
    """Master's own battery is red — that is estate work, so queue it."""
    await context.store.insert_repair_seed(
        RepairSeed(
            seed_key=f"battery-infra-{entry.hook_path}-{context.run_id}",
            found_by=FoundBy.CHECKER,
            repair_class="battery_infra_red",
            red_evidence=(
                f"{entry.battery} is RED against MASTER's own hooks while "
                f"judging {entry.hook_path}, so the estate was already broken "
                f"before this repair. Battery output tail:\n{output[-1500:]}"
            ),
            status=RepairStatus.OPEN,
            artifact_path=entry.hook_path,
            probe=f"cmd: bash tooling/selfheal/batteries/{entry.battery}",
            action=(
                "The battery is red against MASTER's own hooks — repair the "
                "hook it judges, or repair the battery if the scenario itself "
                "has rotted."
            ),
            meta={"run_id": context.run_id},
        )
    )
