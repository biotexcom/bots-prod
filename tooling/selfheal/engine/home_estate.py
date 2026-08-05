"""The home lane — the estate that lives OUTSIDE the repository.

The 27 global skills under `~/.claude/skills` are registered artifacts, but
their registry path is ABSOLUTE, so the git conveyor cannot carry them: a
fixer gets a worktree it cannot use, edits a file outside the repo, commits
nothing, and `repair_fixer_made_no_commit` burns both attempts. This lane is
their conveyor instead —

* delivery is a FILE BACKUP, not a branch (`home_files`),
* the lease is witnessed by a hash manifest, not by `validate_diff_scope`,
* success is a DB STAMP, not a commit (owner-locked 2026-08-05).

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
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.db.pool import open_selfheal_pool
from tooling.selfheal.engine.claude_proc import run_claude
from tooling.selfheal.engine.interlocks import load_door_map
from tooling.selfheal.engine.launchers import (
    PASSPORT_AUDIT_MODEL,
    build_passport_audit_launch,
)
from tooling.selfheal.engine.limits import FROZEN_LIMITS, EngineLimits
from tooling.selfheal.engine.repair_queue import (
    QueuedRepair,
    fetch_home_skill_repairs,
    parse_probe,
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

AuditVerdict = Literal["clean", "stale"]
#: What one home attempt did. `restored` and `failed` differ in whether an
#: edit had to be rolled back — both leave the row open for the next attempt.
HomeOutcome = Literal["stamped", "findings_filed", "fixed", "restored", "failed"]

_STALE_CLASS = "skill_content_stale"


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
    home: Path = Path.home() / ".claude"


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


def build_findings_prescription(
    findings: Sequence[AuditFinding], *, artifact_path: str
) -> tuple[str, str]:
    """`(action, probe)` for a cluster of stale claims — ONE work order.

    Shared by the audit's own findings and by the f6 backfill script, so a
    fixer meets the same wording whoever queued the row.
    """
    items = "\n".join(
        f"{n}. {f.file}:{f.line} — «{f.claim}» → «{f.live_truth}» ({f.source})"
        for n, f in enumerate(findings, start=1)
    )
    action = _PRESCRIPTION_HEAD.format(artifact_path=artifact_path) + items
    return action, _PRESCRIPTION_PROBE.format(artifact_path=artifact_path)


async def _record_failed_attempt(
    context: HomeContext, repair: QueuedRepair, *, attempt: int, reason: str
) -> HomeOutcome:
    """Leave the row OPEN with a red verdict; the runner owns the retry."""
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
    context.tally.home_cost_usd += outcome.cost_usd
    context.tally.home_tokens += outcome.tokens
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
    outcome: object,
    *,
    attempt: int,
) -> HomeOutcome:
    """A clean audit: write the passport, then close the row as fixed."""
    path = repair.artifact_path or ""
    session_id = getattr(outcome, "session_id", None)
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
            tokens=getattr(outcome, "tokens", 0),
            cost_usd=getattr(outcome, "cost_usd", 0.0),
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
            "audit_session_id": session_id,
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
        branch = "audit" if repair.repair_class in PASSPORT_CLASSES else "content fix"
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


async def _ensure_audit_row(
    pool: asyncpg.Pool, store: SelfhealStore, path: str, *, run_id: int
) -> QueuedRepair | None:
    """An open home-lane row for `path`, queueing one if none is open yet.

    The owner asks for a skill by name, not by repair id, and until the
    checker has swept there is usually no row at all. `insert_repair_seed`
    resolves the path to a registered artifact, so an unregistered path
    queues nothing and the caller says so.
    """
    queued = await fetch_home_skill_repairs(pool, limit=200)
    existing = next((r for r in queued if r.artifact_path == path), None)
    if existing is not None:
        return existing
    await store.insert_repair_seed(
        passport_audit_seed(path, seed_key=f"manual-passport-{path}-{run_id}")
    )
    refreshed = await fetch_home_skill_repairs(pool, limit=200)
    return next((r for r in refreshed if r.artifact_path == path), None)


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
