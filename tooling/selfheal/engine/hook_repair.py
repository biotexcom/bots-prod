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

Extracted from `conductor.py` to keep that module readable; the conductor
still owns every decision about WHEN these run. (The 1000-line cap in
`tooling/dry/size_ratchet.py` is real but scans `apps/` and `libs/` only —
it never reaches this package.)
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import replace
from datetime import UTC, datetime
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
from tooling.selfheal.engine.repair_queue import QueuedRepair, governed_paths_of
from tooling.selfheal.engine.shadow import admit_candidate, shadow_lane_for
from tooling.selfheal.engine.shadow_bundle import (
    bundle_dir,
    read_manifest,
    sha256_of,
    write_manifest,
)
from tooling.selfheal.engine.worktrees import (
    commit_paths,
    restamp_config_manifest,
    revert_commit,
)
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
    """True when the battery admits the change — the boolean face of the gate."""
    return await battery_refusal(context, repair, attempt, worktree) is None


async def battery_refusal(
    context: _RunContext, repair: QueuedRepair, attempt: int, worktree: Path
) -> str | None:
    """The battery's refusal TEXT, or None when it admits the change.

    The text is the point (run 78, repair 791): the loop carries
    `outcome.verdict_reason` into attempt 2, so a refusal that lives only in
    the DB row reaches the next RUN but never the next ATTEMPT — the queue
    snapshot predates it. Same words, both places.

    A hook change faces MASTER's battery before the verifier ever sees it.

    Only `kind='hook'` is gated: for every other kind the battery protocol has
    nothing to judge. A non-green verdict fails the attempt WITHOUT merging,
    so there is nothing to revert — a pre-merge red is a discard, not a
    rollback.
    """
    if repair.kind != "hook":
        return None
    config = context.config
    # The run's ONE manifest read — same source as `shadow_lane_repair`, so
    # the lane decision and the battery choice can never disagree mid-run.
    manifest = context.shadow_manifest
    entry = battery_for_hook(manifest, repair.artifact_path)
    if entry is None:
        # split_ready already refuses a batteryless hook; this is the belt.
        logger.warning("repair_skipped_no_battery", repair_id=repair.repair_id)
        return "this hook has no registered battery, so nothing can admit it"

    logger.info("battery_started", repair_id=repair.repair_id, battery=entry.battery)
    if shadow_lane_for(manifest, repair.artifact_path):
        # On this lane the deliverable is the BUNDLE, so judging the bare
        # worktree would judge the untouched OLD hook and admit anything.
        # `admit_candidate` overlays the candidate at its live name first —
        # and validates the bundle, which is the other half of the gate.
        verdict, output = await _admit_shadow(repair, worktree)
    else:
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
        return None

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
    tail = output[-_OUTPUT_TAIL:]
    refusal = f"The hook battery refused this change ({verdict}). Its output:\n{tail}"
    await context.store.merge_repair_meta(
        repair.repair_id,
        {
            # The tail names WHICH scenario failed — the bare tag alone left a
            # red undiagnosable once the worktree was gone.
            "battery_verdict": verdict,
            "battery_output_tail": tail,
            # …and the SAME words become the rejection reason, because that is
            # the one field the attempt loop carries into attempt 2 (run 78,
            # repair 791: a battery refusal stored its tail here and nowhere
            # else, so the second fixer ran blind against a refusal that had
            # already named the failing scenario, and re-shipped it).
            "verdict_reason": refusal,
        },
    )
    if verdict == "battery_infra_red":
        await open_battery_infra_finding(context, entry, output)
    return refusal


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


async def _admit_shadow(
    repair: QueuedRepair, worktree: Path
) -> tuple[BatteryVerdict, str]:
    """Judge a shadow-lane candidate from INSIDE the fixer's worktree.

    `repo_root=worktree` on purpose: the bundle under judgement is the one the
    fixer just wrote, and its own new battery scenarios must be the ones that
    run — that is what makes a TAG PIN provable at install time.
    """
    result = await asyncio.to_thread(
        admit_candidate, repo_root=worktree, hook_path=repair.artifact_path or ""
    )
    if result.ok:
        return "green", result.battery_output
    return (
        result.battery_verdict or "battery_red",
        result.reason + (f"\n{result.battery_output}" if result.battery_output else ""),
    )


async def shadow_lane_repair(context: _RunContext, repair: QueuedRepair) -> bool:
    """Does THIS repair ride the shadow ladder? One reader, one answer.

    The answer comes from `context.shadow_manifest` — the run's ONE manifest
    read — never a fresh disk read: the fixer prompt, the pre-merge gate, the
    landing check and the verifier prompt all ask this within one attempt, and
    a mid-run manifest edit must not hand them different answers (Post-work
    review: this function used to re-read the file on every call)."""
    if repair.kind != "hook":
        return False
    return shadow_lane_for(context.shadow_manifest, repair.artifact_path)


async def stamp_shadow_install(
    context: _RunContext, repair: QueuedRepair, commit_sha: str
) -> bool:
    """Write the three CONDUCTOR-owned stamps into a freshly landed bundle.

    Invariant I6: the fixer may write `stage`, `repair_id` and
    `expected_divergences` and nothing else. `old_sha` is what the enforce
    swap checks the live hook against weeks later, so a fixer-supplied value
    would let a candidate install itself over a hook it never saw;
    `installed_at` and `stage_since` are the clocks the rung window is
    measured on. `stage_since` starts EQUAL to `installed_at` (C13) and moves
    only at a stage flip.
    """
    hook_path = repair.artifact_path or ""
    repo_root = context.config.repo_root
    bundle = bundle_dir(repo_root / ".claude/hooks", hook_path)
    try:
        manifest = await asyncio.to_thread(read_manifest, bundle)
    except ValueError:
        logger.error(
            "shadow_install_unreadable", repair_id=repair.repair_id, bundle=str(bundle)
        )
        return False
    now = datetime.now(UTC)
    await asyncio.to_thread(
        write_manifest,
        bundle,
        replace(
            manifest,
            old_sha=await asyncio.to_thread(sha256_of, repo_root / hook_path),
            installed_at=now,
            stage_since=now,
        ),
    )
    await asyncio.to_thread(
        commit_paths,
        repo_root,
        [str(bundle.relative_to(repo_root))],
        f"chore(selfheal): stamp shadow install for repair {repair.repair_id}",
    )
    await asyncio.to_thread(
        restamp_config_manifest,
        repo_root,
        repair.repair_id,
        governed_paths_of(repair.artifact_path or ""),
    )
    logger.info(
        "shadow_install_stamped",
        repair_id=repair.repair_id,
        run_id=context.run_id,
        commit_sha=commit_sha,
    )
    return True


def refuse_live_hook_edit(
    changed_paths: Iterable[str], *, hook_path: str
) -> tuple[str, ...]:
    """The live-hook paths in a shadow-lane diff — invariant I5, mechanically.

    On this lane the live hook is written ONLY by the conductor's enforce
    swap, weeks after the fixer is gone. A fixer diff that touches it is
    refused before anything merges: prompt wording states the rule, this
    enforces it.
    """
    return tuple(path for path in changed_paths if path == hook_path)


async def _entry_for(context: _RunContext, repair: QueuedRepair) -> BatteryEntry | None:
    manifest = await asyncio.to_thread(load_manifest, context.config.repo_root)
    return battery_for_hook(manifest, repair.artifact_path)


async def _restamp(
    context: _RunContext, repair: QueuedRepair, entry: BatteryEntry
) -> None:
    """The CONDUCTOR re-stamps — never the fixer, which cannot reach the file."""
    sha = await asyncio.to_thread(
        restamp_config_manifest,
        context.config.repo_root,
        repair.repair_id,
        governed_paths_of(repair.artifact_path or ""),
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
