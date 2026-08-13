"""The home lane — the estate that lives OUTSIDE the repository.

The 27 global skills under `~/.claude/skills` are registered artifacts, but
their registry path is ABSOLUTE, so the git conveyor cannot carry them: a
fixer gets a worktree it cannot use, edits a file outside the repo, commits
nothing, and `repair_fixer_made_no_commit` burns both attempts. This lane is
their conveyor instead —

* delivery is a FILE BACKUP, not a branch (`home_files`),
* the lease is witnessed by a hash manifest, not by `validate_diff_scope`,
* success is a DB STAMP, not a commit (owner-locked 2026-08-05).

HONEST LIMIT of the witness: it DETECTS an escape, it cannot UNDO one. Only
the leased skill is ever snapshotted, so a fixer that wrote outside its lease
leaves that write in place; the lane restores the skill, fails the attempt,
logs ERROR and queues an URGENT row naming the escaped paths for a human.
Backing up the whole home estate per attempt would be the only way to undo
it, and that is not what this lane does.

Two branches, dispatched by repair class: a PASSPORT AUDIT (read-only; it
stamps the passport or files the stale claims it found) and a CONTENT FIX
(writes, backed up, witnessed, judged by the same zero-context verifier the
repo lane uses).

Deliberately NOT wired into `_attempt_repair`: honouring "no commit" there
would add five special-case branches to the machine's most safety-critical
function. The queue split (`is_home_skill`) keeps a home row out of it
entirely.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.db.pool import open_selfheal_pool
from tooling.selfheal.engine.claude_proc import ClaudeOutcome, is_env_death, run_claude
from tooling.selfheal.engine.env_deaths import note_env_death
from tooling.selfheal.engine.interlocks import load_door_map
from tooling.selfheal.engine.launchers import (
    PASSPORT_AUDIT_MODEL,
    VERIFIER_MODEL,
    FixerLane,
    build_home_fixer_launch,
    build_passport_audit_launch,
    build_verifier_launch,
    parse_verdict,
)
from tooling.selfheal.engine.limits import FROZEN_LIMITS, EngineLimits
from tooling.selfheal.engine.repair_queue import (
    ProbeSpec,
    QueuedRepair,
    fetch_home_skill_repairs,
    parse_probe,
)
from tooling.selfheal.engine.worktrees import (
    branch_for_fixer,
    create_fixer_worktree,
    remove_fixer_worktree,
)
from tooling.selfheal.home_files import (
    HOME_CLAUDE_DIR,
    SkillBackup,
    backup_skill,
    changes_outside,
    home_estate_digest,
    restore_skill,
    unified_skill_diff,
)
from tooling.selfheal.model import CloseLabel, FoundBy, Provenance, RepairStatus
from tooling.selfheal.store import AttemptResult, RepairSeed, SelfhealStore
from tooling.selfheal.versions import build_fact_sheet

if TYPE_CHECKING:  # the conductor imports THIS module — one-way arrow.
    from tooling.selfheal.engine.conductor import ConductorConfig, _Tally

logger = structlog.get_logger(__name__)

#: Classes the AUDIT branch owns; everything else in the lane is a content
#: fix. Both mean "this skill's passport is not trustworthy right now".
PASSPORT_CLASSES: frozenset[str] = frozenset({"rot_ttl_expired", "passport_missing"})


def is_passport_audit(repair: QueuedRepair) -> bool:
    """The audit/content-fix discriminator — ONE predicate for every ask.

    A forgotten inline `in PASSPORT_CLASSES` check is how a manual audit once
    attached to a content-fix row (the 7e997c790 bug) — route every branch
    decision through here so the next miss is a single-point fix.
    """
    return repair.repair_class in PASSPORT_CLASSES


AuditVerdict = Literal["clean", "stale"]
#: What one home attempt did. `restored` and `failed` differ in whether an
#: edit had to be rolled back — both leave the row open for the next attempt.
#: `unrestored` is the rollback ITSELF failing: the row is left for a human
#: (an urgent row names it) and the loop never retries it.
#: `env_death` is the tri-state's third leg (design ee25a8030 §4.3): the
#: session died without doing any paid work, so the attempt is NOT recorded —
#: the estate is still
#: rolled back, because the fixer may have edited before it died.
HomeOutcome = Literal[
    "stamped",
    "findings_filed",
    "fixed",
    "restored",
    "failed",
    "unrestored",
    "env_death",
]

#: How one row's whole pass ended, as `run_home_skill_repairs` counts it.
WorkResult = Literal["settled", "exhausted", "env_death"]

_STALE_CLASS = "skill_content_stale"
#: A `model_opinion` green is provisional until N clean later uses — the same
#: number the repo lane uses (`conductor._PROVISIONAL_USES`), restated here so
#: the lane does not import the module that imports it.
_PROVISIONAL_USES = 3


@dataclass(frozen=True, slots=True)
class HomeContext:
    """The lane's OWN narrow context — never the conductor's `_RunContext`.

    Same reasoning as `works.py::RetroStore`: a narrow shape keeps the import
    arrow one-way (conductor -> home_estate), lets the tests build a context
    without a conductor, and lets the manual CLI build one without a run.
    """

    config: ConductorConfig
    store: SelfhealStore
    pool: asyncpg.Pool
    run_id: int
    tally: _Tally
    decoy_ids: frozenset[int] = frozenset()
    home: Path = HOME_CLAUDE_DIR


@dataclass(frozen=True, slots=True)
class AuditFinding:
    """One stale claim, with everything needed to correct AND prove it."""

    file: str
    line: str
    claim: str
    live_truth: str
    source: str
    severity: str


@dataclass(frozen=True, slots=True)
class AuditAnswer:
    """One audit's answer, after the conductor's own shape checks."""

    verdict: AuditVerdict
    verified_version: str
    truth_sources: tuple[str, ...]
    findings: tuple[AuditFinding, ...]


def _text(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    return value.strip() if isinstance(value, str) else ""


def _parse_finding(raw: object) -> AuditFinding | None:
    """One finding, or None when it cannot answer for itself.

    A finding without a file, a quoted claim, the live truth AND a source URL
    is unusable twice over: a fixer cannot act on it and a verifier cannot
    judge it. Dropping it here is cheaper than a wasted fixer attempt.
    """
    if not isinstance(raw, dict):
        return None
    required = ("file", "claim", "live_truth", "source")
    if any(not _text(raw, key) for key in required):
        logger.warning("audit_finding_dropped", finding=str(raw)[:200])
        return None
    return AuditFinding(
        file=_text(raw, "file"),
        line=_text(raw, "line") or "?",
        claim=_text(raw, "claim"),
        live_truth=_text(raw, "live_truth"),
        source=_text(raw, "source"),
        severity=_text(raw, "severity") or "medium",
    )


def parse_audit_answer(result_text: str) -> AuditAnswer | None:
    """Read the audit's JSON answer; None when it cannot be trusted.

    Fail-closed on every axis: unparseable, wrong shape, unknown verdict, or
    an empty `verified_version` (a passport that cannot say WHAT was verified
    is not a passport). Unsourced findings are dropped individually.
    """
    try:
        payload = json.loads(result_text)
    except (json.JSONDecodeError, TypeError):
        logger.warning("audit_answer_unparseable", text=result_text[:200])
        return None
    if not isinstance(payload, dict):
        logger.warning("audit_answer_not_an_object", text=result_text[:200])
        return None
    verdict = _text(payload, "verdict")
    verified_version = _text(payload, "verified_version")
    if verdict not in ("clean", "stale") or not verified_version:
        logger.warning(
            "audit_answer_incomplete", verdict=verdict, version=verified_version
        )
        return None
    raw_findings = payload.get("findings")
    findings = tuple(
        finding
        for raw in (raw_findings if isinstance(raw_findings, list) else [])
        if (finding := _parse_finding(raw)) is not None
    )
    raw_sources = payload.get("truth_sources")
    sources = tuple(
        source.strip()
        for source in (raw_sources if isinstance(raw_sources, list) else [])
        if isinstance(source, str) and source.strip()
    )
    return AuditAnswer(
        verdict="stale" if verdict == "stale" else "clean",
        verified_version=verified_version,
        truth_sources=sources,
        findings=findings,
    )


_PRESCRIPTION_HEAD = """\
Correct the stale claims listed below in {artifact_path}. For EACH item: open \
the cited file, verify the cited claim on disk, and edit it so it matches the \
live truth named in the item. If an item is ALREADY correct on disk, leave it \
and say so plainly in your report — an already-fixed item is not a failure.
Change nothing else: no rewrites, no reformatting, no new sections, no new \
claims.
"""

_PRESCRIPTION_PROBE = (
    "text: every listed claim in {artifact_path} now matches the live truth "
    "named in its item, or is reported as already correct, and nothing else "
    "in the skill changed"
)


def _prescription(items: Sequence[str], *, artifact_path: str) -> tuple[str, str]:
    """`(action, probe)` from already-rendered item lines — the ONE template.

    Both producers of a stale-claim work order go through here, so a fixer
    meets identical wording whoever queued the row.
    """
    numbered = "\n".join(f"{n}. {item}" for n, item in enumerate(items, start=1))
    return (
        _PRESCRIPTION_HEAD.format(artifact_path=artifact_path) + numbered,
        _PRESCRIPTION_PROBE.format(artifact_path=artifact_path),
    )


def build_findings_prescription(
    findings: Sequence[AuditFinding], *, artifact_path: str
) -> tuple[str, str]:
    """`(action, probe)` for a cluster of stale claims an AUDIT found.

    Severity rides each line: the schema forces the auditor to rank every
    finding, and the fixer reading this prescription is the ranking's one
    consumer (step-6 review, type-design finding 9).
    """
    return _prescription(
        [
            f"[{f.severity}] {f.file}:{f.line} — «{f.claim}» → "
            f"«{f.live_truth}» ({f.source})"
            for f in findings
        ],
        artifact_path=artifact_path,
    )


def build_evidence_prescription(
    evidences: Sequence[str], *, artifact_path: str
) -> tuple[str, str]:
    """`(action, probe)` for PARKED findings, whose evidence is free text.

    The pilot's rows were written by hand and already read
    "file:line: the skill says «…». Live source says «…»", so they are
    enumerated VERBATIM rather than parsed into fields — a lossy regex over
    someone else's prose would drop exactly the detail a fixer needs.
    """
    return _prescription(
        [evidence.strip() for evidence in evidences], artifact_path=artifact_path
    )


async def _record_failed_attempt(
    context: HomeContext,
    repair: QueuedRepair,
    *,
    attempt: int,
    reason: str,
    verifier_model: str | None = None,
) -> HomeOutcome:
    """Leave the row OPEN with a red verdict; the runner owns the retry.

    `verifier_model` is set ONLY when a verifier actually judged the fix —
    most failure paths (backup failed, session died, lease escape) never got
    that far, and the row must be able to tell the two apart (step-6 review,
    type-design finding 4; the repo lane already preserves this).
    """
    await context.store.record_attempt_result(
        repair.repair_id,
        AttemptResult(
            attempts=attempt,
            status="open",
            run_id=context.run_id,
            tokens=0,
            cost_usd=0.0,
            verdict="red",
            verifier_model=verifier_model,
        ),
    )
    await context.store.merge_repair_meta(repair.repair_id, {"verdict_reason": reason})
    return "failed"


async def run_passport_audit(
    context: HomeContext,
    repair: QueuedRepair,
    *,
    fact_sheet: str,
    attempt: int = 1,
) -> HomeOutcome:
    """Re-verify ONE home skill: stamp its passport, or file what is stale.

    The stamp gate is the CONDUCTOR's, never the model's word: a passport is
    written only when the findings array is empty. A `clean` verdict carrying
    findings is treated as stale — stamping it would restart the rot clock on
    an artifact we already know is wrong and silence the checker for a whole
    TTL (owner 2026-08-04).
    """
    path = repair.artifact_path or ""
    logger.info(
        "passport_audit_started", repair_id=repair.repair_id, artifact_path=path
    )
    launch = build_passport_audit_launch(
        artifact_path=path,
        fact_sheet=fact_sheet,
        limits=context.config.limits,
        budget_usd=context.config.limits.home_skill_budget_usd,
    )
    outcome = await run_claude(launch, claude_bin=context.config.claude_bin)
    context.tally.charge_home(cost_usd=outcome.cost_usd, tokens=outcome.tokens)
    if is_env_death(outcome):
        # An audit that never RAN is not an audit that found nothing — and it
        # changes nothing on disk, so there is nothing to roll back.
        logger.warning(
            "home_audit_env_death", repair_id=repair.repair_id, error=outcome.error
        )
        return "env_death"
    if not outcome.ok:
        logger.warning(
            "passport_audit_completed",
            repair_id=repair.repair_id,
            outcome="failed",
            error=outcome.error,
        )
        return await _record_failed_attempt(
            context,
            repair,
            attempt=attempt,
            reason=f"audit session failed: {outcome.error}",
        )
    answer = parse_audit_answer(outcome.result_text)
    if answer is None:
        logger.warning(
            "passport_audit_completed", repair_id=repair.repair_id, outcome="failed"
        )
        return await _record_failed_attempt(
            context, repair, attempt=attempt, reason="audit answer unusable"
        )
    if answer.verdict == "stale" and not answer.findings:
        # Every finding was dropped for being unsourced. "Stale but I cannot
        # say why" must never quietly become "clean".
        return await _record_failed_attempt(
            context,
            repair,
            attempt=attempt,
            reason="audit reported stale but no finding carried a source",
        )
    if answer.findings:
        return await _file_findings(context, repair, answer, outcome.session_id)
    return await _stamp(context, repair, answer, outcome, attempt=attempt)


async def _stamp(
    context: HomeContext,
    repair: QueuedRepair,
    answer: AuditAnswer,
    outcome: ClaudeOutcome,
    *,
    attempt: int,
) -> HomeOutcome:
    """A clean audit: write the passport, then close the row as fixed."""
    path = repair.artifact_path or ""
    stamped = await context.store.stamp_passport(
        path,
        verified_version=answer.verified_version,
        verified_at=datetime.now(UTC),
        truth_sources=answer.truth_sources,
    )
    if not stamped:
        logger.error("passport_stamp_missed", repair_id=repair.repair_id, path=path)
        return await _record_failed_attempt(
            context,
            repair,
            attempt=attempt,
            reason="no live artifact row owns this path — nothing was stamped",
        )
    await context.store.record_attempt_result(
        repair.repair_id,
        AttemptResult(
            attempts=attempt,
            status="fixed",
            run_id=context.run_id,
            tokens=outcome.tokens,
            cost_usd=outcome.cost_usd,
            # No verdict, no verifier: an audit CHANGES nothing, so no
            # independent judge weighed it and the row must not claim one did.
            verdict=None,
            verifier_model=None,
            commit_sha=None,
            result_summary=answer.verified_version,
        ),
    )
    await context.store.merge_repair_meta(
        repair.repair_id,
        {
            "passport_stamped": True,
            "audit_model": PASSPORT_AUDIT_MODEL,
            "audit_session_id": outcome.session_id,
        },
    )
    logger.info(
        "passport_stamped",
        repair_id=repair.repair_id,
        artifact_path=path,
        verified_version=answer.verified_version,
    )
    logger.info(
        "passport_audit_completed", repair_id=repair.repair_id, outcome="stamped"
    )
    return "stamped"


async def _file_findings(
    context: HomeContext,
    repair: QueuedRepair,
    answer: AuditAnswer,
    session_id: str | None,
) -> HomeOutcome:
    """A stale audit: no stamp, one clustered content-fix row instead."""
    path = repair.artifact_path or ""
    action, probe = build_findings_prescription(answer.findings, artifact_path=path)
    new_id = await context.store.insert_repair_seed(
        RepairSeed(
            seed_key=f"audit-findings-{Path(path).name}-{context.run_id}",
            found_by=FoundBy.CHECKER,
            repair_class=_STALE_CLASS,
            red_evidence="\n".join(
                f"{f.file}:{f.line} claims «{f.claim}»; live truth is "
                f"«{f.live_truth}» ({f.source})"
                for f in answer.findings
            ),
            status=RepairStatus.OPEN,
            # The audit read live vendor pages: its output is foreign text.
            provenance=Provenance.THIRD_PARTY_TEXT,
            artifact_path=path,
            probe=probe,
            action=action,
            meta={"phase": "f6", "audit_session_id": session_id},
        )
    )
    await context.store.close_repair(
        repair.repair_id,
        label=CloseLabel.BECAME_TASK,
        reason=(
            f"audit found {len(answer.findings)} stale claims; no passport "
            f"stamped (owner 2026-08-04) — the corrections ride repair {new_id}"
        ),
    )
    logger.info(
        "passport_audit_findings_filed",
        repair_id=repair.repair_id,
        artifact_path=path,
        findings=len(answer.findings),
        new_repair_id=new_id,
    )
    logger.info(
        "passport_audit_completed",
        repair_id=repair.repair_id,
        outcome="findings_filed",
    )
    return "findings_filed"


@dataclass(frozen=True, slots=True)
class HomeSummary:
    """What one home lane pass did — the conductor's honest remainder."""

    planned: int = 0
    done: int = 0
    skipped: int = 0
    demoted: int = 0


async def _demote_home(
    context: HomeContext, repair: QueuedRepair, attempts: int
) -> None:
    """Two failures = forced demotion back to the queue (D21), as in the repo
    lane: a stuck row parks instead of burning every future Saturday."""
    await context.store.record_attempt_result(
        repair.repair_id,
        AttemptResult(
            attempts=attempts,
            status="waiting",
            run_id=context.run_id,
            tokens=0,
            cost_usd=0.0,
            verdict="red",
        ),
    )
    logger.info("home_repair_demoted", repair_id=repair.repair_id, attempts=attempts)


def _home_skip_reason(repair: QueuedRepair, doors: Mapping[str, str]) -> str | None:
    """Why this home row cannot run now; None when it can.

    The per-kind door is checked HERE too, not only at the master breaker:
    `door_skill` may be shut on its own, and a shut door must stop the lane
    exactly as it stops the git one.
    """
    if parse_probe(repair.probe) is None:
        return "unparseable_probe"
    if doors.get("door_skill") != "open":
        return "door_closed"
    return None


async def run_home_skill_repairs(context: HomeContext) -> HomeSummary:
    """Work the out-of-repo skill queue: audits and content fixes.

    Sequential by design — the cap is 4 and every attempt is a paid session,
    while leases are per-artifact and one row per artifact is the normal
    shape, so there is nothing for parallelism to win here.

    Never raises into the conductor: it returns a summary and logs, and the
    run's batch-boundary catch-all stays the last resort.
    """
    limits = context.config.limits
    queued = await fetch_home_skill_repairs(
        context.pool, limit=limits.home_skill_repairs_per_run
    )
    if not queued:
        # No queue => the fact sheet is never built: it reads 42 live
        # endpoints, and building it for nothing is pure waste.
        return HomeSummary()
    logger.info("home_lane_started", queued=len(queued))
    doors = await load_door_map(context.store)
    sheet = await asyncio.to_thread(build_fact_sheet)
    fact_sheet = sheet.render()
    summary = HomeSummary()
    for worker_n, repair in enumerate(queued):
        reason = _home_skip_reason(repair, doors)
        if reason is not None:
            logger.info(
                "home_repair_skipped",
                reason=reason,
                repair_id=repair.repair_id,
                artifact_path=repair.artifact_path,
            )
            summary = replace(summary, skipped=summary.skipped + 1)
            continue
        if context.tally.home_cost_usd >= limits.home_skill_budget_usd:
            logger.warning(
                "home_lane_budget_stop",
                spent_usd=context.tally.home_cost_usd,
                repair_id=repair.repair_id,
            )
            summary = replace(summary, skipped=summary.skipped + 1)
            continue
        summary = replace(summary, planned=summary.planned + 1)
        result = await _work_one(
            context, repair, worker_n=worker_n, fact_sheet=fact_sheet
        )
        if result == "settled":
            summary = replace(summary, done=summary.done + 1)
        elif result == "exhausted":
            await _demote_home(context, repair, limits.attempts_per_repair)
            summary = replace(summary, demoted=summary.demoted + 1)
        # `env_death`: the row is untouched and stays OPEN for the next run —
        # neither done nor demoted, because nothing was ever attempted.
    logger.info(
        "home_lane_completed",
        planned=summary.planned,
        done=summary.done,
        skipped=summary.skipped,
        demoted=summary.demoted,
        cost_usd=round(context.tally.home_cost_usd, 4),
    )
    return summary


async def _work_one(
    context: HomeContext, repair: QueuedRepair, *, worker_n: int, fact_sheet: str
) -> WorkResult:
    """Attempt one home row up to the frozen cap; say how it ended.

    ONE retry policy for both branches — the audit and the content fix differ
    in what they do, never in how many chances they get.
    """
    limits = context.config.limits
    is_audit = is_passport_audit(repair)
    # The verifier's last refusal rides into the next attempt — the REASON
    # only, never the failed edit (design ee25a8030 §4.10). Same rule as the repo lane.
    reason = repair.verdict_reason
    for attempt in range(repair.attempts + 1, limits.attempts_per_repair + 1):
        if context.tally.home_cost_usd >= limits.home_skill_budget_usd:
            logger.warning(
                "home_lane_budget_stop",
                spent_usd=context.tally.home_cost_usd,
                repair_id=repair.repair_id,
            )
            return "exhausted"
        outcome = (
            await run_passport_audit(
                context, repair, fact_sheet=fact_sheet, attempt=attempt
            )
            if is_audit
            else await run_home_content_fix(
                # The row carries its own last refusal into the launch.
                context,
                replace(repair, verdict_reason=reason),
                attempt=attempt,
                worker_n=worker_n,
            )
        )
        if outcome in ("stamped", "findings_filed", "fixed"):
            # A REAL outcome resets the consecutive-deaths fuse here too —
            # the repo lane's twin line; without it a repo-lane death plus a
            # much later home-lane death read as "consecutive" (post-work
            # review).
            context.tally.note_real_outcome()
            return "settled"
        if outcome == "env_death":
            # The same rule as the repo lane: no attempt consumed, no
            # demotion — but the row's death count and the run's fuse move.
            await note_env_death(
                context.store,
                context.pool,
                repair,
                run_id=context.run_id,
                tally=context.tally,
            )
            return "env_death"
        if outcome == "unrestored":
            # The live tree may be corrupted and an URGENT row already names
            # it. A retry would back up the corruption as the new known-good
            # baseline — a human settles this one, never the loop.
            return "settled"
    return "exhausted"


async def rerun_probe(
    spec: ProbeSpec, cwd: Path, *, timeout_s: int = 600
) -> tuple[str | None, bool]:
    """FACT tier: the CONDUCTOR reruns the probe — never the fixer (C3).

    ONE implementation, two callers (the repo lane delegates here): a second
    copy of a subprocess contract is a second thing to keep in step.
    """
    if spec.tier != "fact":
        return None, False
    try:
        result = await asyncio.to_thread(
            subprocess.run,
            ["bash", "-c", spec.body],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        logger.warning("probe_rerun_timeout", probe=spec.body[:200])
        return "exit=timeout", False
    except (OSError, UnicodeDecodeError) as exc:
        # A vanished cwd (the worktree died) or a probe emitting non-UTF8
        # bytes must read as a failed rerun, not crash the whole attempt —
        # both lanes call through here (step-6 review).
        logger.warning("probe_rerun_unrunnable", probe=spec.body[:200], error=str(exc))
        return f"exit=error ({type(exc).__name__}: {exc})", False
    output = f"exit={result.returncode}\n{result.stdout}{result.stderr}"
    return output, result.returncode == 0


def _changed_inside(
    before: Mapping[str, str], after: Mapping[str, str], root: Path
) -> tuple[str, ...]:
    """Paths under `root` whose content changed — the fixer's actual edit."""
    fence = str(root) + "/"
    return tuple(
        sorted(
            path
            for path in set(before) | set(after)
            if path.startswith(fence) and before.get(path) != after.get(path)
        )
    )


async def _open_lease_violation(
    context: HomeContext, repair: QueuedRepair, escaped: tuple[str, ...]
) -> None:
    """Queue an URGENT row: a fixer wrote outside its lease and got away with
    it until the witness caught it. That is a governance failure, not a bad
    fix, so it is escalated against the ruler itself rather than the skill.

    Best-effort BY DESIGN: the loud `home_witness_violation` log and the
    restore have already happened, so a DB refusal here (an unresolvable
    artifact path, say) must be reported — never allowed to turn a caught
    escape into a crashed run.
    """
    try:
        await _insert_lease_violation(context, repair, escaped)
    except asyncpg.PostgresError as exc:
        logger.error(
            "home_lease_violation_not_queued",
            repair_id=repair.repair_id,
            error=str(exc),
        )


async def _insert_lease_violation(
    context: HomeContext, repair: QueuedRepair, escaped: tuple[str, ...]
) -> None:
    await context.store.insert_repair_seed(
        RepairSeed(
            seed_key=f"home-lease-violation-{repair.repair_id}-{context.run_id}",
            found_by=FoundBy.CHECKER,
            repair_class="home_lease_violation",
            red_evidence=(
                f"the home fixer for repair {repair.repair_id} "
                f"({repair.artifact_path}) changed files OUTSIDE its leased "
                f"skill: {', '.join(escaped)}. The attempt is failed and a "
                "restore from backup follows; if that restore fails too, its "
                "own urgent home_restore_failed row says so."
            ),
            status=RepairStatus.OPEN,
            artifact_path=".claude/rules/selfheal.md",
            probe=(
                "text: a home fixer cannot change anything outside its leased "
                "skill dir, and the witness proves it"
            ),
            action=(
                "Investigate how the home fixer reached the paths named in the "
                "evidence despite --add-dir and the deny rules, then close the "
                "hole. Change nothing else."
            ),
            meta={"priority": "urgent", "escaped": list(escaped)},
        )
    )


async def _open_restore_failure(
    context: HomeContext, repair: QueuedRepair, backup: SkillBackup
) -> None:
    """Queue an URGENT row: a restore failed, the live skill may be corrupted.

    The gravest event this lane has — worse than an escape, because nothing
    on disk is known-good any more and the next backup would snapshot the
    corruption as the new baseline. Best-effort like `_open_lease_violation`:
    the ERROR log has already fired, a DB refusal must not crash the run.
    """
    try:
        await context.store.insert_repair_seed(
            RepairSeed(
                seed_key=(f"home-restore-failed-{repair.repair_id}-{context.run_id}"),
                found_by=FoundBy.CHECKER,
                repair_class="home_restore_failed",
                red_evidence=(
                    f"restoring {repair.artifact_path} from the snapshot "
                    f"{backup.root} FAILED after a failed fix attempt "
                    f"(repair {repair.repair_id}). The live skill may be "
                    "half-edited, and every later backup would launder that "
                    "state into the new baseline."
                ),
                status=RepairStatus.OPEN,
                artifact_path=".claude/rules/selfheal.md",
                probe=(
                    "text: the live skill tree matches a known-good state "
                    "and its open repair rows reflect reality"
                ),
                action=(
                    "A HUMAN must compare the live skill dir against the "
                    "named snapshot, put the tree right by hand, then close "
                    "this row. Do not launch fixers at the skill before that."
                ),
                meta={
                    "priority": "urgent",
                    "snapshot": str(backup.root),
                    "skill": str(repair.artifact_path),
                },
            )
        )
    except asyncpg.PostgresError as exc:
        logger.error(
            "home_restore_failure_not_queued",
            repair_id=repair.repair_id,
            error=str(exc),
        )


async def run_home_content_fix(
    context: HomeContext, repair: QueuedRepair, *, attempt: int, worker_n: int
) -> HomeOutcome:
    """Repair a skill that lives outside the repo: back up, fix, judge, keep.

    Every failure path restores the snapshot, so the estate is byte-identical
    to how the attempt found it unless a VERIFIER said green. The witness is
    what makes that promise real: `--add-dir` fences the intent, but the CLI
    docs are explicit that deny rules "don't apply to arbitrary subprocesses",
    so the outcome is proven by a hash manifest instead of trusted.
    """
    config = context.config
    skill = Path(repair.artifact_path or "")
    spec = parse_probe(repair.probe)
    if spec is None:  # pragma: no cover - split_ready filtered these already
        return await _record_failed_attempt(
            context, repair, attempt=attempt, reason="unparseable probe"
        )
    logger.info(
        "home_fix_started",
        repair_id=repair.repair_id,
        artifact_path=str(skill),
        attempt=attempt,
    )
    backup = await asyncio.to_thread(
        backup_skill,
        skill,
        backups_dir=config.backups_dir,
        now=datetime.now(UTC),
    )
    if backup is None:
        # No rollback would exist, so nothing may be edited (the
        # `packages.py::backup_plugin_data` law).
        logger.error(
            "home_fix_backup_failed", repair_id=repair.repair_id, path=str(skill)
        )
        return await _record_failed_attempt(
            context, repair, attempt=attempt, reason="the skill could not be backed up"
        )
    before = await asyncio.to_thread(home_estate_digest, context.home)
    branch = branch_for_fixer(context.run_id, worker_n)
    worktree = await asyncio.to_thread(
        create_fixer_worktree,
        config.repo_root,
        run_id=context.run_id,
        worker_n=worker_n,
        artifact_path=str(skill),
        probe_tier=spec.tier,
    )
    crashed = True
    try:
        result = await _fix_in_worktree(
            context,
            repair,
            spec=spec,
            attempt=attempt,
            worker_n=worker_n,
            worktree=worktree,
            backup=backup,
            before=before,
        )
        crashed = False
        return result
    finally:
        if crashed:
            # The net for the path nobody wrote: an exception AFTER the fixer
            # may have edited the live skill (a DB blip, the run's wall-clock
            # cancellation). The anticipated branches restore on their own;
            # without this, the docstring's "every failure path restores"
            # would be a lie for exactly the unanticipated ones. A finally,
            # not an `except Exception` — it must fire on CancelledError too.
            if not await asyncio.to_thread(restore_skill, backup):
                logger.error(
                    "home_fix_crash_restore_failed",
                    repair_id=repair.repair_id,
                    snapshot=str(backup.root),
                )
            else:
                logger.warning("home_fix_crashed_restored", repair_id=repair.repair_id)
        await asyncio.to_thread(
            remove_fixer_worktree, config.repo_root, worktree, branch
        )


async def _restore_and_fail(
    context: HomeContext,
    repair: QueuedRepair,
    backup: SkillBackup,
    *,
    attempt: int,
    reason: str,
    outcome: HomeOutcome,
    verifier_model: str | None = None,
) -> HomeOutcome:
    """Roll the skill back, then record the failed attempt.

    A FAILED restore outranks the original failure: the live skill may be
    corrupted, so the recorded reason says so, an URGENT row escalates it to
    a human, and the returned outcome is `unrestored` — never the clean
    label the caller asked for (`restore_skill`'s own contract:
    "the caller logs ERROR and opens an urgent finding").
    """
    if not await asyncio.to_thread(restore_skill, backup):
        # An unrestored tree is worse than a failed fix — it must be loud.
        logger.error(
            "home_fix_restore_failed",
            repair_id=repair.repair_id,
            snapshot=str(backup.root),
        )
        await _open_restore_failure(context, repair, backup)
        reason = (
            f"{reason} — AND the restore from {backup.root} FAILED: "
            "the on-disk skill may be corrupted, do not retry before a human "
            "checks it"
        )
        outcome = "unrestored"
    else:
        logger.info("home_fix_restored", repair_id=repair.repair_id, reason=reason)
    await _record_failed_attempt(
        context, repair, attempt=attempt, reason=reason, verifier_model=verifier_model
    )
    logger.info("home_fix_completed", repair_id=repair.repair_id, outcome=outcome)
    return outcome


async def _restore_after_env_death(
    context: HomeContext, repair: QueuedRepair, backup: SkillBackup
) -> HomeOutcome:
    """Roll the skill back WITHOUT recording an attempt (design ee25a8030 §4.3).

    The estate must return to its pre-attempt state — the fixer may have
    edited before its process died — but nothing is booked against the row:
    an environment death is not a failed attempt. A failed restore still
    outranks everything and goes to a human, exactly as elsewhere.
    """
    if not await asyncio.to_thread(restore_skill, backup):
        logger.error(
            "home_fix_restore_failed",
            repair_id=repair.repair_id,
            snapshot=str(backup.root),
        )
        await _open_restore_failure(context, repair, backup)
        return "unrestored"
    logger.warning("home_fixer_env_death", repair_id=repair.repair_id)
    return "env_death"


async def _fix_in_worktree(
    context: HomeContext,
    repair: QueuedRepair,
    *,
    spec: ProbeSpec,
    attempt: int,
    worker_n: int,
    worktree: Path,
    backup: SkillBackup,
    before: Mapping[str, str],
) -> HomeOutcome:
    """The fixer round itself, with the worktree already leased."""
    config = context.config
    skill = Path(repair.artifact_path or "")
    outcome = await run_claude(
        build_home_fixer_launch(
            repair,
            lane=FixerLane(attempt=attempt, worker_n=worker_n),
            run_id=context.run_id,
            worktree=worktree,
            limits=config.limits,
            budget_left_usd=config.limits.home_skill_budget_usd,
        ),
        claude_bin=config.claude_bin,
    )
    context.tally.charge_home(cost_usd=outcome.cost_usd, tokens=outcome.tokens)
    if outcome.session_id is not None:
        await context.store.merge_repair_meta(
            repair.repair_id, {"fixer_session_id": outcome.session_id}
        )
    if is_env_death(outcome):
        return await _restore_after_env_death(context, repair, backup)
    if not outcome.ok:
        return await _restore_and_fail(
            context,
            repair,
            backup,
            attempt=attempt,
            reason=f"the home fixer session failed: {outcome.error}",
            outcome="failed",
        )
    after = await asyncio.to_thread(home_estate_digest, context.home)
    escaped = changes_outside(before, after, allowed_root=skill)
    if escaped:
        logger.error(
            "home_witness_violation",
            repair_id=repair.repair_id,
            artifact_path=str(skill),
            paths=list(escaped),
        )
        await _open_lease_violation(context, repair, escaped)
        return await _restore_and_fail(
            context,
            repair,
            backup,
            attempt=attempt,
            reason=f"the fixer wrote outside its lease: {', '.join(escaped)}",
            outcome="restored",
        )
    if not _changed_inside(before, after, skill):
        # This lane's own `repair_fixer_made_no_commit`: it measures the EDIT,
        # which is the only thing a home fix produces. Caught here, before a
        # verifier is paid to red an empty diff.
        return await _restore_and_fail(
            context,
            repair,
            backup,
            attempt=attempt,
            reason="the fixer changed nothing in the skill",
            outcome="failed",
        )
    return await _judge_home_fix(
        context,
        repair,
        spec=spec,
        attempt=attempt,
        worktree=worktree,
        backup=backup,
        summary=outcome.result_text,
    )


async def _judge_home_fix(
    context: HomeContext,
    repair: QueuedRepair,
    *,
    spec: ProbeSpec,
    attempt: int,
    worktree: Path,
    backup: SkillBackup,
    summary: str,
) -> HomeOutcome:
    """The SAME zero-context verifier the repo lane uses, on a backup diff."""
    config = context.config
    rerun_output, fact_green = await rerun_probe(spec, worktree)
    diff = await asyncio.to_thread(unified_skill_diff, backup)
    sandbox = Path(tempfile.mkdtemp(prefix="selfheal-home-verifier-"))
    try:
        verifier = await run_claude(
            build_verifier_launch(
                spec=spec,
                rerun_output=rerun_output,
                diff=diff,
                red_evidence_present=bool(repair.red_evidence),
                cwd=sandbox,
                limits=config.limits,
                prescription=repair.action,
            ),
            claude_bin=config.claude_bin,
        )
    finally:
        try:
            shutil.rmtree(sandbox)
        except OSError as exc:
            logger.warning(
                "verifier_sandbox_cleanup_failed", sandbox=str(sandbox), detail=str(exc)
            )
    context.tally.charge_home(cost_usd=verifier.cost_usd, tokens=verifier.tokens)
    verdict, reason, unmet = parse_verdict(verifier.result_text if verifier.ok else "")
    if unmet:
        await context.store.merge_repair_meta(
            repair.repair_id, {"unmet_parts": list(unmet)}
        )
    if verifier.session_id is not None:
        await context.store.merge_repair_meta(
            repair.repair_id, {"verifier_session_id": verifier.session_id}
        )
    if not (verdict == "green" and (spec.tier != "fact" or fact_green)):
        return await _restore_and_fail(
            context,
            repair,
            backup,
            attempt=attempt,
            reason=reason or "the verifier refused the fix",
            outcome="restored",
            # A verifier genuinely judged this one — the row must say which.
            verifier_model=VERIFIER_MODEL,
        )
    if repair.repair_id in context.decoy_ids:
        # A decoy repairs nothing, so its "fix" is never kept — but the green
        # verdict IS recorded: that is the breaker's evidence (D27.1).
        if not await asyncio.to_thread(restore_skill, backup):
            # The decoy's fake edit is still LIVE in the real estate — the
            # one lane where a decoy touches real state in place, so the
            # restore check is load-bearing here (step-6 review).
            logger.error(
                "home_fix_restore_failed",
                repair_id=repair.repair_id,
                snapshot=str(backup.root),
            )
            await _open_restore_failure(context, repair, backup)
        else:
            logger.info("decoy_verdict_recorded_not_kept", repair_id=repair.repair_id)
    await context.store.record_attempt_result(
        repair.repair_id,
        AttemptResult(
            attempts=attempt,
            status="fixed",
            run_id=context.run_id,
            tokens=verifier.tokens,
            cost_usd=verifier.cost_usd,
            verdict="green",
            verifier_model=VERIFIER_MODEL,
            green_tier=spec.tier,
            # There is no commit: the artifact lives outside the repository.
            commit_sha=None,
            result_summary=summary,
            provisional_until_uses=(
                _PROVISIONAL_USES if spec.tier == "model_opinion" else None
            ),
        ),
    )
    await context.store.merge_repair_meta(
        repair.repair_id, {"backup": str(backup.root)}
    )
    logger.info(
        "home_fix_completed",
        repair_id=repair.repair_id,
        outcome="fixed",
        green_tier=spec.tier,
    )
    return "fixed"


async def _print_queue(pool: asyncpg.Pool, limits: EngineLimits) -> None:
    """READ-ONLY: what the home lane would take, and under which caps.

    Deliberately not `conductor --run-type manual`: with `state.doors` open
    that is a production run, not a check — it would launch real fixers
    against the live repo queue.
    """
    store = SelfhealStore(pool)
    doors = await load_door_map(store)
    queued = await fetch_home_skill_repairs(
        pool, limit=limits.home_skill_repairs_per_run
    )
    print(
        f"home lane — caps: {limits.home_skill_repairs_per_run} repairs/run, "
        f"${limits.home_skill_budget_usd:.2f}/run"
    )
    print(
        f"doors: master={await store.get_state('doors') or 'unset'} "
        f"door_skill={doors.get('door_skill')}"
    )
    if not queued:
        print("(nothing queued)")
        return
    for repair in queued:
        spec = parse_probe(repair.probe)
        branch = "audit" if is_passport_audit(repair) else "content fix"
        print(
            f"  {repair.repair_id:>4} · {repair.repair_class} · {branch} · "
            f"{spec.tier if spec else 'UNPARSEABLE PROBE'} · {repair.artifact_path}"
        )


def passport_audit_seed(path: str, *, seed_key: str) -> RepairSeed:
    """The row an audit records its outcome on — the machine's memory of it.

    One shape, two producers: the checker queues it weekly (`checker-passport-…`)
    and the manual CLI queues it on demand, so an owner-run audit lands in the
    same ledger a Saturday one does.
    """
    return RepairSeed(
        seed_key=seed_key,
        found_by=FoundBy.CHECKER,
        repair_class="passport_missing",
        red_evidence=(
            f"{path} has no passport: nothing records what was verified about "
            "it, or when, so the rot clock cannot start and the checker is "
            "blind to it."
        ),
        status=RepairStatus.OPEN,
        artifact_path=path,
        probe=(
            f"text: {path} carries a passport (verified_version + verified_at) "
            "stamped from a clean audit"
        ),
        action=(
            f"Audit {path} against the current-versions fact sheet and its own "
            "truth sources; stamp the passport if every claim holds, else file "
            "the stale claims."
        ),
    )


def _passport_row_for(
    repairs: tuple[QueuedRepair, ...], path: str
) -> QueuedRepair | None:
    """The OPEN passport-class row for `path` in a fetched queue, if any."""
    return next(
        (r for r in repairs if r.artifact_path == path and is_passport_audit(r)),
        None,
    )


async def _ensure_audit_row(
    pool: asyncpg.Pool, store: SelfhealStore, path: str, *, run_id: int
) -> QueuedRepair | None:
    """An open PASSPORT row for `path`, queueing one if none is open yet.

    The owner asks for a skill by name, not by repair id, and until the
    checker has swept there is usually no row at all. `insert_repair_seed`
    resolves the path to a registered artifact, so an unregistered path
    queues nothing and the caller says so.

    Only a PASSPORT-class row is reused. A skill may well have an open
    content-fix row (its corrections) at the same time, and recording an
    audit's outcome there would close a legitimate work order `became_task`
    and file a duplicate of it — the audit queues its own row instead.
    """
    queued = await fetch_home_skill_repairs(pool, limit=200)
    existing = _passport_row_for(queued, path)
    if existing is not None:
        return existing
    await store.insert_repair_seed(
        passport_audit_seed(path, seed_key=f"manual-passport-{path}-{run_id}")
    )
    refreshed = await fetch_home_skill_repairs(pool, limit=200)
    return _passport_row_for(refreshed, path)


async def _audit_one(pool: asyncpg.Pool, path: str) -> None:
    """Owner-runnable single-skill audit against the LIVE database."""
    # Imported HERE, not at module level: the conductor imports this module,
    # so a top-level import back would close the cycle. Only this CLI entry
    # point — never the lane itself — needs the conductor's own shapes.
    from tooling.selfheal.engine.conductor import ConductorConfig, _Tally

    store = SelfhealStore(pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="owner")
    structlog.contextvars.bind_contextvars(run_id=run_id)
    repair = await _ensure_audit_row(pool, store, path, run_id=run_id)
    if repair is None:
        print(f"{path} is not a registered home skill — nothing to audit")
        return
    tally = _Tally()
    context = HomeContext(
        config=ConductorConfig(run_type="manual", triggered_by="owner"),
        store=store,
        pool=pool,
        run_id=run_id,
        tally=tally,
    )
    sheet = await asyncio.to_thread(build_fact_sheet)
    outcome = await run_passport_audit(context, repair, fact_sheet=sheet.render())
    print(f"repair {repair.repair_id} -> {outcome} (${tally.home_cost_usd:.2f})")


async def _main() -> None:
    parser = argparse.ArgumentParser(description="the selfheal home-skill lane")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--list", action="store_true", help="print the queue and caps; change nothing"
    )
    group.add_argument("--audit", metavar="SKILL_DIR", help="audit ONE home skill")
    args = parser.parse_args()
    setup_logging(json_logs=False)
    async with open_selfheal_pool() as pool:
        if args.list:
            await _print_queue(pool, FROZEN_LIMITS)
        else:
            await _audit_one(pool, args.audit)


if __name__ == "__main__":
    asyncio.run(_main())
