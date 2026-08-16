"""The shadow ladder's impure half: the candidate judge and its CLI.

`admit_candidate` is ONE implementation with TWO consumers, and the difference
between them is deliberate (§C5):

- `battery_admits` (the install-time gate) calls it with MASTER's battery file
  against the fixer's worktree — the change under test must not control its own
  judge;
- the repair row's `cmd:` probe calls it from inside the worktree, so the
  fixer's OWN new scenarios actually run and its self-check means something.

Either way the battery is run against an OVERLAY — the hooks dir with the
bundle's files at their LIVE names — so the candidate is judged as if
installed, without a byte being written into the tree under judgement.
"""

from __future__ import annotations

import argparse
import asyncio
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import structlog

from tooling.selfheal.engine.batteries import (
    BatteryEntry,
    BatteryVerdict,
    judge_hook_change,
    load_manifest,
)
from tooling.selfheal.engine.repair_queue import governed_paths_of
from tooling.selfheal.engine.shadow_bundle import (
    STANZA_MARKER,
    RungTally,
    ShadowManifest,
    ShadowStage,
    build_candidate_hooks_dir,
    evaluate_rung,
    parse_shadow_events,
    read_manifest,
    sha256_of,
    tally_rung,
    validate_bundle,
    write_manifest,
)
from tooling.selfheal.engine.worktrees import commit_paths, restamp_config_manifest
from tooling.selfheal.store import AttemptResult

if TYPE_CHECKING:  # pragma: no cover — the conductor imports THIS module
    from tooling.selfheal.engine.conductor import _RunContext

logger = structlog.get_logger(__name__)

#: Why a candidate left the ladder without being enforced.
ParkReason = Literal[
    "disagreement", "superseded", "insufficient_traffic", "battery_red"
]

#: `state` key holding how far into the event log the last run read.
_OFFSET_KEY = "shadow_log_offset"
#: Below this the log is not worth a generation of its own.
_ROTATE_AT_BYTES = 64 * 1024


@dataclass(frozen=True, slots=True)
class AdmitResult:
    """Whether a candidate bundle may be installed, and why not when it may not."""

    ok: bool
    #: "" when ok; otherwise ONE sentence, quoted into the prompt and the row.
    reason: str
    battery_verdict: BatteryVerdict | None = None
    battery_output: str = ""

    def __post_init__(self) -> None:
        if self.ok != (self.reason == ""):
            raise ValueError(
                "an admitted candidate carries no reason; a refusal names one"
            )


def shadow_lane_for(
    manifest: Mapping[str, BatteryEntry], hook_path: str | None
) -> bool:
    """Does a MACHINE repair of this hook ride the shadow ladder?

    The manifest flag is the ONE predicate (C2) — read by the lease, the
    prompt footers, `battery_admits`, the landing refusal and the merge stamp,
    so all six can never disagree. An unknown path is False: the six
    info/lifecycle hooks, the three libs and `commit-ledger-gate.sh` keep the
    direct-edit flow they have today, byte for byte.
    """
    if hook_path is None:
        return False
    entry = manifest.get(hook_path)
    return entry is not None and entry.shadow


def admit_candidate(*, repo_root: Path, hook_path: str) -> AdmitResult:
    """Judge one candidate bundle: flagged, valid, and green as if installed."""
    manifest = load_manifest(repo_root)
    entry = manifest.get(hook_path)
    if entry is None or not entry.shadow:
        return AdmitResult(
            ok=False,
            reason=(
                f"{hook_path} is not on the shadow lane — its manifest row "
                "carries no `shadow: true`, so it is repaired by editing it"
            ),
        )
    problems = validate_bundle(
        repo_root=repo_root,
        hook_path=hook_path,
        battery_file=entry.battery,
        stanza_marker=STANZA_MARKER,
    )
    if problems:
        return AdmitResult(ok=False, reason="; ".join(problems))
    logger.info("shadow_admit_started", hook=hook_path, battery=entry.battery)
    with tempfile.TemporaryDirectory(prefix="shadow-admit-") as raw_dest:
        dest = Path(raw_dest)
        build_candidate_hooks_dir(
            hooks_dir=repo_root / ".claude/hooks", hook_path=hook_path, dest=dest
        )
        verdict, output = judge_hook_change(
            repo_root=repo_root, entry=entry, worktree=dest
        )
    logger.info(
        "shadow_admit_completed", hook=hook_path, battery=entry.battery, verdict=verdict
    )
    if verdict != "green":
        return AdmitResult(
            ok=False,
            reason=(
                f"the battery {entry.battery} is {verdict} against the candidate "
                "overlaid at its live name"
            ),
            battery_verdict=verdict,
            battery_output=output,
        )
    return AdmitResult(
        ok=True, reason="", battery_verdict=verdict, battery_output=output
    )


@dataclass(frozen=True, slots=True)
class ShadowLegSummary:
    """What one Saturday did to the live ladders."""

    disabled: int = 0
    promoted: int = 0
    enforced: int = 0
    parked: int = 0

    @property
    def transitions(self) -> int:
        """Every state change the owner's report owes a line to."""
        return self.disabled + self.promoted + self.enforced + self.parked


async def ingest_shadow_events(context: _RunContext) -> int:
    """Step 3c — read the real-traffic log, record metrics, advance the offset.

    UNGATED on purpose (C10): it spends no tokens and writes nothing to git, so
    it runs even with the doors closed — the numbers stay honest while the
    repair machine is stopped.

    Rotation is by BYTE OFFSET stored in `state`, never by truncation: a live
    session may be appending to that file at this very moment, and truncating
    it would silently eat its events. The run ingests
    `[stored_offset, size_at_read)` and stores the new offset.
    """
    repo_root = context.config.repo_root
    run_dir = _run_dir(repo_root)
    log = run_dir / "events.jsonl"
    if not log.is_file():
        return 0
    stored = await context.store.get_state(_OFFSET_KEY)
    offset = int(stored) if stored and stored.isdigit() else 0
    text, new_offset = await asyncio.to_thread(_read_from, log, offset)
    if new_offset == offset:
        return 0
    lines = text.splitlines()
    total = 0
    bundles = await asyncio.to_thread(_live_bundles, repo_root)
    for bundle in bundles:
        manifest = _safe_manifest(bundle)
        if manifest is None:
            continue
        hook = bundle.name
        tally = tally_rung(
            parse_shadow_events(lines, hook=hook), since=_window_start(manifest)
        )
        total += tally.firings
        await _record_metrics(context, hook=hook, manifest=manifest, tally=tally)
    await context.store.set_state(
        _OFFSET_KEY,
        str(new_offset),
        reason="hook-shadow events ingested up to this byte",
        changed_by="conductor",
    )
    await asyncio.to_thread(_rotate, log, new_offset, bool(bundles))
    logger.info("shadow_events_ingested", events=len(lines), offset=new_offset)
    return total


async def settle_shadow_ladders(context: _RunContext) -> ShadowLegSummary:
    """Step 8a — kills, promotions, the enforce swap, expiry, housekeeping.

    Behind the doors + owner-claim gates (C10), because every branch below
    that changes anything COMMITS TO MASTER.
    """
    repo_root = context.config.repo_root
    logger.info("shadow_leg_started", run_id=context.run_id)
    disabled = await _process_disable_flags(context)
    promoted = enforced = parked = 0
    for bundle in await asyncio.to_thread(_live_bundles, repo_root):
        outcome = await _advance_one_ladder(context, bundle)
        promoted += outcome == "promoted"
        enforced += outcome == "enforced"
        parked += outcome == "parked"
    await asyncio.to_thread(
        _prune_quarantine,
        _run_dir(repo_root),
        context.config.limits.shadow_max_age_weeks,
    )
    summary = ShadowLegSummary(
        disabled=disabled, promoted=promoted, enforced=enforced, parked=parked
    )
    logger.info(
        "shadow_leg_completed",
        run_id=context.run_id,
        disabled=summary.disabled,
        promoted=summary.promoted,
        enforced=summary.enforced,
        parked=summary.parked,
    )
    return summary


async def _process_disable_flags(context: _RunContext) -> int:
    """One kill flag = one dead candidate. The flag already stopped it running
    park-wide at write time; this is the bookkeeping that follows."""
    repo_root = context.config.repo_root
    run_dir = _run_dir(repo_root)
    disabled = 0
    for flag in await asyncio.to_thread(_disable_flags, run_dir):
        hook = flag.name.removesuffix(".disabled")
        bundle = repo_root / ".claude/hooks/shadows" / hook
        manifest = _safe_manifest(bundle)
        quarantine = _latest_quarantine(run_dir, hook)
        await _remove_bundle(
            context,
            bundle,
            message=(
                f"chore(selfheal): disable shadow for repair "
                f"{manifest.repair_id if manifest else '?'} — undeclared disagreement"
            ),
        )
        if manifest is not None:
            await _park(
                context,
                manifest.repair_id,
                reason="disagreement",
                detail={
                    "killed_at": _now().isoformat(),
                    "quarantine": quarantine.name if quarantine else None,
                },
            )
        logger.warning("shadow_disabled", hook=hook, quarantine=str(quarantine))
        await asyncio.to_thread(flag.unlink, True)
        disabled += 1
    return disabled


async def _advance_one_ladder(context: _RunContext, bundle: Path) -> str:
    """Promote, enforce, expire — or leave the rung open for another week."""
    manifest = _safe_manifest(bundle)
    if manifest is None:
        return "skipped"
    limits = context.config.limits
    log = _run_dir(context.config.repo_root) / "events.jsonl"
    lines = (
        await asyncio.to_thread(log.read_text, "utf-8") if log.is_file() else ""
    ).splitlines()
    tally = tally_rung(
        parse_shadow_events(lines, hook=bundle.name), since=_window_start(manifest)
    )
    verdict = evaluate_rung(
        tally, age_days=_age_days(manifest.stage_since), limits=limits
    )
    if not verdict.clean:
        if _age_days(manifest.installed_at) > limits.shadow_max_age_weeks * 7:
            await _remove_bundle(
                context,
                bundle,
                message=(
                    f"chore(selfheal): retire the aged-out shadow for repair "
                    f"{manifest.repair_id}"
                ),
            )
            await _park(
                context,
                manifest.repair_id,
                reason="insufficient_traffic",
                detail={"rung": verdict.reason, "firings": tally.firings},
            )
            return "parked"
        logger.info("shadow_rung_open", hook=bundle.name, reason=verdict.reason)
        return "open"
    if manifest.stage is ShadowStage.SHADOW:
        await _promote_to_warn(context, bundle, manifest)
        return "promoted"
    return await _enforce_swap(context, bundle, manifest, tally)


async def _promote_to_warn(
    context: _RunContext, bundle: Path, manifest: ShadowManifest
) -> None:
    """The candidate starts speaking up, still without deciding anything.

    The commit result is deliberately not checked — the same law as
    `_remove_bundle`: the dispatcher reads `shadow.json` straight off disk, so
    the promotion has already taken effect; a refused commit costs the git
    audit trail only, and `engine_commit_failed` is already logged."""
    await asyncio.to_thread(
        write_manifest,
        bundle,
        replace(manifest, stage=ShadowStage.WARN, stage_since=_now()),
    )
    await asyncio.to_thread(
        commit_paths,
        context.config.repo_root,
        [str(bundle.relative_to(context.config.repo_root))],
        f"chore(selfheal): promote shadow {bundle.name} to warn "
        f"(repair {manifest.repair_id})",
    )
    await _stamp_shadow_meta(
        context,
        manifest.repair_id,
        {"stage": "warn", "stage_since": _now().isoformat()},
    )
    logger.info("shadow_promoted", hook=bundle.name, repair_id=manifest.repair_id)


async def _enforce_swap(
    context: _RunContext, bundle: Path, manifest: ShadowManifest, tally: RungTally
) -> str:
    """The end of the ladder — mechanical, and guarded three ways."""
    repo_root = context.config.repo_root
    live = repo_root / ".claude/hooks" / f"{bundle.name}.sh"
    if manifest.old_sha != await asyncio.to_thread(sha256_of, live):
        # Grill 6: master moved under the candidate. Installing it now would
        # silently revert whatever landed in between.
        await _remove_bundle(
            context,
            bundle,
            message=(
                f"chore(selfheal): drop the superseded shadow for repair "
                f"{manifest.repair_id}"
            ),
        )
        await _park(context, manifest.repair_id, reason="superseded", detail={})
        return "parked"
    old_bytes = await asyncio.to_thread(live.read_bytes)
    candidate = bundle / f"{bundle.name}.sh"
    await asyncio.to_thread(_install_over, candidate, live)
    swap_sha = await _remove_bundle(
        context,
        bundle,
        message=(
            f"feat(selfheal): enforce the shadow candidate for repair "
            f"{manifest.repair_id}"
        ),
        also_add=[str(live.relative_to(repo_root))],
    )
    if swap_sha is None:
        # git recorded nothing (`engine_commit_failed` is already logged): an
        # ENVIRONMENT fault, not the candidate's. A `fixed` row must carry its
        # commit — the evidence law — so undo the byte-swap, bring the bundle
        # back from git, and leave the rung to retry next Saturday.
        await asyncio.to_thread(live.write_bytes, old_bytes)
        await asyncio.to_thread(_restore_bundle_from_git, repo_root, bundle)
        await asyncio.to_thread(
            restamp_config_manifest,
            repo_root,
            manifest.repair_id,
            governed_paths_of(str(live.relative_to(repo_root))),
        )
        logger.error(
            "shadow_enforce_commit_failed",
            hook=bundle.name,
            repair_id=manifest.repair_id,
        )
        return "open"
    entry = load_manifest(repo_root).get(f".claude/hooks/{bundle.name}.sh")
    verdict = "green"
    if entry is not None:
        verdict, _ = await asyncio.to_thread(
            judge_hook_change, repo_root=repo_root, entry=entry, worktree=repo_root
        )
    if verdict != "green":
        await asyncio.to_thread(live.write_bytes, old_bytes)
        await asyncio.to_thread(
            commit_paths,
            repo_root,
            [str(live.relative_to(repo_root))],
            f"revert(selfheal): the enforced candidate for repair "
            f"{manifest.repair_id} is {verdict}",
        )
        # The revert is a hook-content change like any other: without this
        # re-stamp the approved-config sha stays at the SWAPPED tree and the
        # config watchman false-fires on every later session.
        await asyncio.to_thread(
            restamp_config_manifest,
            repo_root,
            manifest.repair_id,
            governed_paths_of(str(live.relative_to(repo_root))),
        )
        await _park(
            context,
            manifest.repair_id,
            reason="battery_red",
            detail={"verdict": verdict},
        )
        return "parked"
    await asyncio.to_thread(
        restamp_config_manifest,
        repo_root,
        manifest.repair_id,
        governed_paths_of(str(live.relative_to(repo_root))),
    )
    await context.store.record_attempt_result(
        manifest.repair_id,
        AttemptResult(
            attempts=1,
            status="fixed",
            run_id=context.run_id,
            tokens=0,
            cost_usd=0.0,
            verdict="green",
            green_tier="fact",
            commit_sha=swap_sha,
            result_summary=(
                f"shadow ladder: {tally.firings} firings over "
                f"{_age_days(manifest.installed_at):.0f} days, {tally.intended} "
                "declared divergences, 0 disagreements"
            ),
        ),
    )
    await _stamp_shadow_meta(
        context, manifest.repair_id, {"stage": "enforced", "firings": tally.firings}
    )
    logger.info("shadow_enforced", hook=bundle.name, repair_id=manifest.repair_id)
    return "enforced"


async def _park(
    context: _RunContext,
    repair_id: int,
    *,
    reason: ParkReason,
    detail: Mapping[str, object],
) -> None:
    """Send a row back to the queue with the ladder's reason on it."""
    await context.store.record_attempt_result(
        repair_id,
        AttemptResult(
            attempts=1,
            status="waiting",
            run_id=context.run_id,
            tokens=0,
            cost_usd=0.0,
        ),
    )
    await _stamp_shadow_meta(context, repair_id, {"park_reason": reason, **detail})
    logger.info("shadow_parked", repair_id=repair_id, reason=reason)


async def _stamp_shadow_meta(
    context: _RunContext, repair_id: int, shadow: Mapping[str, object]
) -> None:
    """Merge into `meta.shadow` AND clear `reported_at`.

    Every transition must re-reach the owner: the catch-up report renders rows
    whose `reported_at` is absent, so clearing it here is what puts a kill or a
    promotion in the next report (design §4.5-5).
    """
    row = await context.pool.fetchrow(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    existing = dict((row["meta"] or {}).get("shadow", {})) if row else {}
    await context.store.merge_repair_meta(repair_id, {"shadow": {**existing, **shadow}})
    await context.pool.execute(
        "UPDATE repairs SET meta = meta - 'reported_at' WHERE id = $1", repair_id
    )


async def _record_metrics(
    context: _RunContext, *, hook: str, manifest: ShadowManifest, tally: RungTally
) -> None:
    """Four numbers per hook — grill 3: the streak's COMPOSITION is what makes
    it legible, so agreements, declared divergences and errors are separate."""
    meta = {
        "hook": hook,
        "stage": manifest.stage.value,
        "repair_id": str(manifest.repair_id),
    }
    for name, value in (
        ("shadow_firings", tally.firings),
        ("shadow_agreements", tally.agreements),
        ("shadow_intended", tally.intended),
        ("shadow_errors", tally.errors),
    ):
        await context.store.insert_metric(
            scope="artifact",
            name=name,
            value=float(value),
            recorded_at=_now(),
            meta=dict(meta),
        )


async def _remove_bundle(
    context: _RunContext,
    bundle: Path,
    *,
    message: str,
    also_add: list[str] | None = None,
) -> str | None:
    """Delete a bundle and commit it — C9: a `git rm`, never a revert.

    A revert of the install commit would conflict with the conductor's own
    later stamp commits. A failed commit is logged, never raised: the FLAG (or
    the swap) is the safety property, and it has already taken effect.
    """
    repo_root = context.config.repo_root
    if not bundle.exists():
        return None
    await asyncio.to_thread(shutil.rmtree, bundle, True)
    paths = [str(bundle.relative_to(repo_root)), *(also_add or [])]
    sha = await asyncio.to_thread(commit_paths, repo_root, paths, message)
    # Removing a bundle touches only that bundle's own governed files.
    await asyncio.to_thread(
        restamp_config_manifest,
        repo_root,
        0,
        (str(bundle.relative_to(repo_root)),),
    )
    return sha


def _install_over(candidate: Path, live: Path) -> None:
    shutil.copyfile(candidate, live)
    live.chmod(candidate.stat().st_mode)


def _restore_bundle_from_git(repo_root: Path, bundle: Path) -> None:
    """Best-effort un-delete after a refused swap commit: the bundle is still
    committed, so checkout brings it back; a failure here is the same broken
    git the refused commit already reported, and is not worth a second log."""
    subprocess.run(
        [
            "git",
            "-C",
            str(repo_root),
            "checkout",
            "--",
            str(bundle.relative_to(repo_root)),
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def _live_bundles(repo_root: Path) -> tuple[Path, ...]:
    shadows = repo_root / ".claude/hooks/shadows"
    if not shadows.is_dir():
        return ()
    return tuple(sorted(p for p in shadows.iterdir() if (p / "shadow.json").is_file()))


def _disable_flags(run_dir: Path) -> tuple[Path, ...]:
    if not run_dir.is_dir():
        return ()
    return tuple(sorted(run_dir.glob("*.disabled")))


def _latest_quarantine(run_dir: Path, hook: str) -> Path | None:
    dumps = sorted(run_dir.glob(f"disagree-*-{hook}.json"))
    return dumps[-1] if dumps else None


def _prune_quarantine(run_dir: Path, max_age_weeks: int) -> None:
    if not run_dir.is_dir():
        return
    cutoff = _now().timestamp() - max_age_weeks * 7 * 86400
    for dump in run_dir.glob("disagree-*.json"):
        if dump.stat().st_mtime < cutoff:
            dump.unlink(missing_ok=True)


def _read_from(log: Path, offset: int) -> tuple[str, int]:
    """Read `[offset, size)` — and start over when the file shrank (rotation)."""
    with log.open("r", encoding="utf-8", errors="replace") as handle:
        size = log.stat().st_size
        if offset > size:
            offset = 0
        handle.seek(offset)
        return handle.read(), size


def _rotate(log: Path, offset: int, live_ladders: bool) -> None:
    """Keep ONE generation of the ingested prefix, and only when it is the
    whole file — a concurrent appender's bytes are never dropped.

    Never while a ladder is live: `settle_shadow_ladders` re-tallies each
    rung's WHOLE window from this file in the SAME run, minutes after ingest —
    a rotation here would wipe the window's evidence right before the rung is
    judged, so under real traffic nothing could ever promote. Growth stays
    bounded by the ladders themselves: a bundle leaves the tree at enforce,
    park or kill, and the age cap parks it after `shadow_max_age_weeks`.
    """
    if live_ladders:
        return
    if log.stat().st_size != offset or offset < _ROTATE_AT_BYTES:
        return
    log.replace(log.with_suffix(".jsonl.1"))


def _safe_manifest(bundle: Path) -> ShadowManifest | None:
    try:
        return read_manifest(bundle)
    except ValueError as exc:
        logger.error("shadow_manifest_unreadable", bundle=str(bundle), error=str(exc))
        return None


def _run_dir(repo_root: Path) -> Path:
    """The COMMON git dir's runtime home — one for the checkout and every
    worktree, so a kill flag is honoured park-wide (grill 5)."""
    done = subprocess.run(
        [
            "git",
            "-C",
            str(repo_root),
            "rev-parse",
            "--path-format=absolute",
            "--git-common-dir",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    common = done.stdout.strip() if done.returncode == 0 else ""
    return Path(common or repo_root / ".git") / "hook-shadow"


def _age_days(since: datetime | None) -> float:
    if since is None:
        return 0.0
    return (_now() - since).total_seconds() / 86400


def _window_start(manifest: ShadowManifest) -> datetime:
    """The rung's window opens at the LAST transition, so a rung already spent
    cannot be spent again on the next one."""
    return (
        manifest.stage_since
        or manifest.installed_at
        or datetime.min.replace(tzinfo=UTC)
    )


def _now() -> datetime:
    """The machine stamps UTC end to end (timezone.md, the selfheal row)."""
    return datetime.now(UTC)


def _main() -> int:
    """`--admit <hook path>` is the shadow lane's probe; `--list` is for a human.

    One line on stdout on success, one on stderr on failure, because a `cmd:`
    probe's captured output is quoted into the verifier's prompt.
    """
    parser = argparse.ArgumentParser(prog="tooling.selfheal.engine.shadow")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--admit", metavar="HOOK_PATH")
    group.add_argument("--list", action="store_true")
    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parents[3]
    if args.list:
        for path, entry in sorted(load_manifest(repo_root).items()):
            if entry.shadow:
                print(f"{path}\t{entry.battery}")
        return 0
    result = admit_candidate(repo_root=repo_root, hook_path=args.admit)
    if not result.ok:
        print(f"NOT ADMITTED {args.admit}: {result.reason}", file=sys.stderr)
        if result.battery_output:
            print(result.battery_output[-2000:], file=sys.stderr)
        return 1
    print(f"ADMITTED {args.admit}: the battery is green against the candidate")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
