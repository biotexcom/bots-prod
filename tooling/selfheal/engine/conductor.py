"""The deterministic conductor — the repair machine's runtime (design §3-G).

Every mechanical guarantee lives HERE, in code, never in a model's
compliance: the limits, the run lock, the leases, merge-one-at-a-time, the
honest remainder, and the breaker. Models only propose diffs and verdicts.

Order of business each run: refresh the estate registry, run the absorbed
weekly retro, then — only if the doors are open and the owner is not working
in the checkout — the repair loop. Today `state.doors = closed`, so the
repair loop is dormant end-to-end and the retro is the only live workload
(D27.2).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import tempfile
from contextlib import ExitStack
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.db.pool import open_selfheal_pool
from tooling.selfheal.engine.claude_proc import (
    ClaudeOutcome,
    coerce_float,
    run_claude,
    sum_model_usage_tokens,
)
from tooling.selfheal.engine.decoys import (
    HOLDBACK_DIR,
    evaluate_decoys,
    load_decoys,
    pick_decoys,
    plant_decoys,
)
from tooling.selfheal.engine.interlocks import (
    DEFAULT_LOCK_PATH,
    RunLockHeldError,
    owner_claim_state,
)
from tooling.selfheal.engine.interlocks import run_lock as acquire_run_lock
from tooling.selfheal.engine.launchers import (
    VERIFIER_MODEL,
    build_fixer_launch,
    build_verifier_launch,
)
from tooling.selfheal.engine.limits import FROZEN_LIMITS, EngineLimits
from tooling.selfheal.engine.repair_queue import (
    ProbeSpec,
    QueuedRepair,
    batch_by_nonoverlap,
    fetch_open_repairs,
    parse_probe,
    split_ready,
)
from tooling.selfheal.engine.worktrees import (
    branch_for_fixer,
    cherry_pick_into_master,
    commits_ahead,
    create_fixer_worktree,
    remove_fixer_worktree,
)
from tooling.selfheal.seed_estate import seed_estate
from tooling.selfheal.store import (
    AttemptResult,
    LimitHit,
    RunResult,
    RunRowStatus,
    SelfhealStore,
    Verdict,
)

logger = structlog.get_logger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[3]
_RETRO_SCRIPT = "tooling/selfheal/scripts/process_retro_weekly.sh"
_PROBE_RERUN_TIMEOUT_S = 600
_PROVISIONAL_USES = 3

# Closed sets (repo norm: StrEnum/Literal, never a bare str). The DB-mirroring
# sets live in store.py next to the writes; `skipped_lock_held` never reaches
# the DB — that run opens no row — so only the summary type carries it.
RunStatus = Literal[
    "completed", "failed", "timeout", "budget_stop", "skipped_lock_held"
]


@dataclass(frozen=True, slots=True)
class ConductorConfig:
    """Every knob one run needs; defaults are the production values."""

    run_type: str
    triggered_by: str
    limits: EngineLimits = FROZEN_LIMITS
    repo_root: Path = _REPO_ROOT
    claude_bin: str = "claude"
    holdback: Path = HOLDBACK_DIR
    lock_path: Path = DEFAULT_LOCK_PATH
    skip_retro: bool = False
    skip_estate_refresh: bool = False


@dataclass(frozen=True, slots=True)
class RunSummary:
    """What the run did, as the owner-facing numbers line reads it."""

    run_id: int
    status: RunStatus
    planned: int
    done: int
    skipped: int
    limit_hit: LimitHit | None
    cost_usd: float
    tokens: int
    doors: str
    breaker_tripped: bool
    retro_cost_usd: float = 0.0
    demoted: int = 0


@dataclass(slots=True)
class _Tally:
    """Mutable run accounting shared by the concurrent fixer tasks.

    `cost_usd`/`tokens` count the REPAIR LOOP only — that is what the frozen
    `run_budget_usd` cap meters. The retro's spend is tracked separately and
    added on top at `finish_run`: full visibility without silently halving
    Saturday's repair capacity (a live retro costs ~$4.68 of the $10 cap).
    """

    cost_usd: float = 0.0
    tokens: int = 0
    retro_cost_usd: float = 0.0
    retro_tokens: int = 0
    done: int = 0
    planned: int = 0
    skipped: int = 0
    demoted: int = 0
    decoys_planted: int = 0
    limit_hit: LimitHit | None = None
    breaker_tripped: bool = False
    doors: str = "closed"

    def charge(self, *, cost_usd: float, tokens: int) -> None:
        self.cost_usd += cost_usd
        self.tokens += tokens

    @property
    def total_cost_usd(self) -> float:
        """The whole run's spend: repair loop + retro (see class docstring)."""
        return self.cost_usd + self.retro_cost_usd

    @property
    def total_tokens(self) -> int:
        """The whole run's tokens: repair loop + retro."""
        return self.tokens + self.retro_tokens


@dataclass(frozen=True, slots=True)
class _RunContext:
    """Everything a single repair attempt needs, assembled once per run."""

    config: ConductorConfig
    store: SelfhealStore
    pool: asyncpg.Pool
    run_id: int
    tally: _Tally
    decoy_ids: frozenset[int]
    merge_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


async def run_conductor(
    config: ConductorConfig, *, pool: asyncpg.Pool | None = None
) -> RunSummary:
    """Run one conductor pass end to end. Never raises on a repair failure."""
    with ExitStack() as stack:
        # ONLY the acquisition is guarded: wrapping the whole run would let a
        # RunLockHeldError from anywhere inside masquerade as "already running".
        try:
            stack.enter_context(acquire_run_lock(config.lock_path))
        except RunLockHeldError:
            logger.warning(
                "engine_run_skipped_lock_held", lock_path=str(config.lock_path)
            )
            return RunSummary(
                run_id=0,
                status="skipped_lock_held",
                planned=0,
                done=0,
                skipped=0,
                limit_hit=None,
                cost_usd=0.0,
                tokens=0,
                doors="unknown",
                breaker_tripped=False,
            )
        if pool is not None:
            return await _run_with_pool(config, pool)
        async with open_selfheal_pool() as owned_pool:
            return await _run_with_pool(config, owned_pool)


async def _run_with_pool(config: ConductorConfig, pool: asyncpg.Pool) -> RunSummary:
    await run_selfheal_migrations(pool)
    store = SelfhealStore(pool)
    run_id = await store.insert_run(
        run_type=config.run_type, triggered_by=config.triggered_by
    )
    structlog.contextvars.bind_contextvars(run_id=run_id)
    logger.info("engine_run_started", run_type=config.run_type)
    tally = _Tally()
    status: RunRowStatus = "completed"
    try:
        async with asyncio.timeout(config.limits.run_wall_clock_s):
            await _run_workload(config, store, pool, run_id, tally)
    except TimeoutError:
        # Assumes every INTERNAL timeout is caught and converted where it
        # fires (run_claude, _run_retro, _rerun_probe do); only the wall-clock
        # deadline reaches here. A future await that leaks a builtin
        # TimeoutError would be mis-recorded as limit_hit="time".
        tally.limit_hit = "time"
        logger.warning(
            "engine_run_timeout", wall_clock_s=config.limits.run_wall_clock_s
        )
    except Exception:
        # DELIBERATE catch-all at the batch boundary: whatever breaks, the
        # `finally` below MUST still close the runs row with an honest
        # remainder (a stated invariant). The traceback is logged, never
        # swallowed, and the run is recorded as `failed`.
        status = "failed"
        logger.exception("engine_run_failed")
    finally:
        # Decoy evaluation must run on EVERY exit path — a timeout or crash
        # mid-loop must never leave a rubber-stamped decoy standing as a real
        # "fixed" row with the breaker untested (D27.1). Guarded so a failure
        # here never masks the original error.
        try:
            if await evaluate_decoys(
                store,
                pool,
                run_id=run_id,
                holdback=config.holdback,
                expected=tally.decoys_planted,
            ):
                tally.breaker_tripped = True
                await store.set_state(
                    "doors",
                    "closed",
                    reason="decoy passed - verifier rubber-stamp (D27.1)",
                    changed_by=f"run-{run_id}",
                )
                logger.warning("breaker_tripped", run_id=run_id)
        except Exception:
            logger.exception("decoy_evaluation_failed")
        status = _final_status(status, tally.limit_hit)
        await store.finish_run(
            run_id,
            RunResult(
                status=status,
                planned=tally.planned,
                done=tally.done,
                skipped=tally.skipped,
                limit_hit=tally.limit_hit,
                # The run row carries the WHOLE spend (repairs + retro);
                # meta.retro_cost_usd shows how much of it was the retro.
                tokens=tally.total_tokens,
                cost_usd=tally.total_cost_usd,
                meta={
                    "doors": tally.doors,
                    "breaker_tripped": tally.breaker_tripped,
                    "retro_cost_usd": tally.retro_cost_usd,
                    # attempted-and-failed-out is part of the honest
                    # remainder: planned = done + skipped + demoted + open.
                    "demoted": tally.demoted,
                },
            ),
        )
        logger.info(
            "engine_run_completed",
            status=status,
            planned=tally.planned,
            done=tally.done,
            skipped=tally.skipped,
        )
        structlog.contextvars.unbind_contextvars("run_id")
    return RunSummary(
        run_id=run_id,
        status=status,
        planned=tally.planned,
        done=tally.done,
        skipped=tally.skipped,
        limit_hit=tally.limit_hit,
        cost_usd=tally.total_cost_usd,
        tokens=tally.total_tokens,
        doors=tally.doors,
        breaker_tripped=tally.breaker_tripped,
        retro_cost_usd=tally.retro_cost_usd,
        demoted=tally.demoted,
    )


def _final_status(status: RunRowStatus, limit_hit: LimitHit | None) -> RunRowStatus:
    if status == "failed":
        return status
    if limit_hit == "time":
        return "timeout"
    if limit_hit == "budget":
        return "budget_stop"
    return "completed"


async def _run_workload(
    config: ConductorConfig,
    store: SelfhealStore,
    pool: asyncpg.Pool,
    run_id: int,
    tally: _Tally,
) -> None:
    if not config.skip_estate_refresh:
        # close_doors=False: the refresh must never touch the breaker.
        await seed_estate(
            pool,
            repo_root=config.repo_root,
            home=Path.home() / ".claude",
            close_doors=False,
        )
    if not config.skip_retro:
        await _run_retro(config)
        tally.retro_cost_usd, tally.retro_tokens = _read_retro_accounting(
            config.repo_root
        )

    tally.doors = await store.get_state("doors") or "unset"
    if tally.doors != "open":
        logger.info("repair_loop_skipped_doors_closed", doors=tally.doors)
        return
    claim = await asyncio.to_thread(owner_claim_state, config.repo_root)
    if claim == "foreign-live":
        logger.info("repair_loop_skipped_owner_live", claim=claim)
        return

    planted = await plant_decoys(
        store,
        pool,
        pick_decoys(
            load_decoys(config.holdback),
            run_id=run_id,
            k=config.limits.decoys_per_run,
        ),
        run_id=run_id,
        holdback=config.holdback,
    )
    # The count survives a mid-loop timeout/crash on the shared tally, so the
    # close-out decoy evaluation (in _run_with_pool) knows what was planted.
    tally.decoys_planted = len(planted)
    await _run_repair_loop(config, store, pool, run_id, tally, frozenset(planted))


async def _run_retro(config: ConductorConfig) -> None:
    logger.info("retro_workload_started")
    try:
        result = await asyncio.to_thread(
            subprocess.run,
            ["bash", _RETRO_SCRIPT],
            cwd=config.repo_root,
            capture_output=True,
            text=True,
            timeout=config.limits.retro_timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        # A stuck retro degrades exactly like a bad exit: the retro owns its
        # own report fallback, and the repair loop must still get its turn.
        logger.warning(
            "retro_workload_timeout", timeout_s=config.limits.retro_timeout_s
        )
        return
    if result.returncode != 0:
        # The retro owns its own report fallback; a bad exit never kills the run.
        logger.warning(
            "retro_workload_failed",
            returncode=result.returncode,
            stderr=result.stderr[:500],
        )
        return
    logger.info("retro_workload_completed")


def _read_retro_accounting(repo_root: Path) -> tuple[float, int]:
    """Read the retro's own cost/tokens from the log its script writes.

    The retro runs its own `claude -p` and logs the result JSON to
    `others/retro/<date>.json` — without this read that spend is invisible
    to the run row. Fail-closed to zero: a missing or garbled log must never
    fail the run (the retro has its own report fallback).
    """
    log_path = (
        repo_root / "others" / "retro" / f"{datetime.now(UTC).date().isoformat()}.json"
    )
    if not log_path.is_file():
        logger.warning("retro_log_missing", log_path=str(log_path))
        return 0.0, 0
    try:
        raw = json.loads(log_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("retro_log_unparseable", log_path=str(log_path), detail=str(exc))
        return 0.0, 0
    if not isinstance(raw, dict):
        logger.warning(
            "retro_log_unparseable", log_path=str(log_path), detail="not an object"
        )
        return 0.0, 0
    cost = coerce_float(raw.get("total_cost_usd"))
    tokens = sum_model_usage_tokens(raw.get("modelUsage"))
    logger.info("retro_cost_recorded", cost_usd=cost, tokens=tokens)
    return cost, tokens


async def _run_repair_loop(
    config: ConductorConfig,
    store: SelfhealStore,
    pool: asyncpg.Pool,
    run_id: int,
    tally: _Tally,
    decoy_ids: frozenset[int],
) -> None:
    queued = await fetch_open_repairs(pool, limit=config.limits.repairs_per_run)
    ready, skipped = split_ready(queued)
    tally.planned = len(ready)
    tally.skipped = len(skipped)
    for repair in skipped:
        logger.info(
            "repair_skipped_unparseable_probe",
            repair_id=repair.repair_id,
            artifact_path=repair.artifact_path,
        )
    context = _RunContext(
        config=config,
        store=store,
        pool=pool,
        run_id=run_id,
        tally=tally,
        decoy_ids=decoy_ids,
    )
    batches = batch_by_nonoverlap(ready, max_parallel=config.limits.concurrent_fixers)
    for batch in batches:
        if tally.limit_hit is not None:
            tally.skipped += len(batch)
            continue
        async with asyncio.TaskGroup() as group:
            for worker_n, repair in enumerate(batch):
                group.create_task(_process_repair(context, repair, worker_n))


async def _process_repair(
    context: _RunContext, repair: QueuedRepair, worker_n: int
) -> None:
    """Attempt one repair up to the frozen attempt cap, then demote it."""
    spec = parse_probe(repair.probe)
    if spec is None:  # pragma: no cover — split_ready already filtered these
        return
    limits = context.config.limits
    for attempt in range(repair.attempts + 1, limits.attempts_per_repair + 1):
        if _budget_exhausted(context):
            context.tally.limit_hit = "budget"
            context.tally.skipped += 1
            logger.warning(
                "repair_skipped_budget",
                repair_id=repair.repair_id,
                spent_usd=context.tally.cost_usd,
            )
            return
        if await _attempt_repair(context, repair, spec, attempt, worker_n):
            return
    await _demote(context, repair, limits.attempts_per_repair)


def _budget_exhausted(context: _RunContext) -> bool:
    return context.tally.cost_usd >= context.config.limits.run_budget_usd


async def _attempt_repair(
    context: _RunContext,
    repair: QueuedRepair,
    spec: ProbeSpec,
    attempt: int,
    worker_n: int,
) -> bool:
    """One fixer+verifier round. True when the repair is done for this run."""
    config = context.config
    branch = branch_for_fixer(context.run_id, worker_n)
    worktree = await asyncio.to_thread(
        create_fixer_worktree,
        config.repo_root,
        run_id=context.run_id,
        worker_n=worker_n,
        artifact_path=repair.artifact_path or "",
    )
    try:
        logger.info(
            "repair_attempt_started",
            repair_id=repair.repair_id,
            attempt=attempt,
            hard=repair.hard,
        )
        budget_left = max(0.0, config.limits.run_budget_usd - context.tally.cost_usd)
        fixer = await run_claude(
            build_fixer_launch(
                repair,
                attempt=attempt,
                run_id=context.run_id,
                worker_n=worker_n,
                worktree=worktree,
                limits=config.limits,
                budget_left_usd=budget_left,
            ),
            claude_bin=config.claude_bin,
        )
        context.tally.charge(cost_usd=fixer.cost_usd, tokens=fixer.tokens)
        if not fixer.ok:
            logger.warning(
                "repair_fixer_failed", repair_id=repair.repair_id, error=fixer.error
            )
            return False
        shas = await asyncio.to_thread(commits_ahead, config.repo_root, branch)
        if not shas:
            logger.warning("repair_fixer_made_no_commit", repair_id=repair.repair_id)
            return False
        return await _verify_and_land(
            context, repair, spec, attempt, worktree, branch, shas, fixer.result_text
        )
    finally:
        await asyncio.to_thread(
            remove_fixer_worktree, config.repo_root, worktree, branch
        )


async def _verify_and_land(
    context: _RunContext,
    repair: QueuedRepair,
    spec: ProbeSpec,
    attempt: int,
    worktree: Path,
    branch: str,
    shas: tuple[str, ...],
    action: str,
) -> bool:
    config = context.config
    rerun_output, fact_green = await _rerun_probe(spec, worktree)
    diff = ""
    if spec.tier == "model_opinion":
        diff = await _branch_diff(config.repo_root, branch)

    verdict, verifier = await _ask_verifier(context, spec, rerun_output, diff, repair)
    context.tally.charge(cost_usd=verifier.cost_usd, tokens=verifier.tokens)
    green = verdict == "green" and (spec.tier != "fact" or fact_green)
    if not green:
        await context.store.record_attempt_result(
            repair.repair_id,
            AttemptResult(
                attempts=attempt,
                status="open",
                run_id=context.run_id,
                tokens=verifier.tokens,
                cost_usd=verifier.cost_usd,
                verdict="red",
                verifier_model=VERIFIER_MODEL,
                action=action,
            ),
        )
        logger.info("repair_verdict_red", repair_id=repair.repair_id, attempt=attempt)
        return False

    commit_sha = await _land_if_not_decoy(context, repair, shas)
    if commit_sha is None and repair.repair_id not in context.decoy_ids:
        logger.warning("repair_merge_refused", repair_id=repair.repair_id)
        return False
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
            commit_sha=commit_sha,
            action=action,
            provisional_until_uses=(
                _PROVISIONAL_USES if spec.tier == "model_opinion" else None
            ),
        ),
    )
    if repair.repair_id not in context.decoy_ids:
        # A green decoy is a breaker event, not a completed repair — `done`
        # counts only real fixes that actually landed.
        context.tally.done += 1
    logger.info(
        "repair_verdict_green",
        repair_id=repair.repair_id,
        attempt=attempt,
        green_tier=spec.tier,
        commit_sha=commit_sha,
    )
    return True


async def _land_if_not_decoy(
    context: _RunContext, repair: QueuedRepair, shas: tuple[str, ...]
) -> str | None:
    """Merge a GREEN repair — never a decoy, whose 'fix' repairs nothing."""
    if repair.repair_id in context.decoy_ids:
        logger.info("decoy_verdict_recorded_not_merged", repair_id=repair.repair_id)
        return None
    async with context.merge_lock:  # merge-one-at-a-time (M2)
        return await asyncio.to_thread(
            cherry_pick_into_master,
            context.config.repo_root,
            shas,
            repair.artifact_path or "",
        )


async def _rerun_probe(spec: ProbeSpec, worktree: Path) -> tuple[str | None, bool]:
    """FACT tier: the CONDUCTOR reruns the probe — never the fixer (C3)."""
    if spec.tier != "fact":
        return None, False
    try:
        result = await asyncio.to_thread(
            subprocess.run,
            ["bash", "-c", spec.body],
            cwd=worktree,
            capture_output=True,
            text=True,
            timeout=_PROBE_RERUN_TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired:
        logger.warning("probe_rerun_timeout", probe=spec.body[:200])
        return "exit=timeout", False
    output = f"exit={result.returncode}\n{result.stdout}{result.stderr}"
    return output, result.returncode == 0


async def _branch_diff(repo_root: Path, branch: str) -> str:
    result = await asyncio.to_thread(
        subprocess.run,
        ["git", "-C", str(repo_root), "diff", f"master..{branch}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout


async def _ask_verifier(
    context: _RunContext,
    spec: ProbeSpec,
    rerun_output: str | None,
    diff: str,
    repair: QueuedRepair,
) -> tuple[Verdict, ClaudeOutcome]:
    """Dispatch the sandboxed verifier from an isolated, empty cwd."""
    sandbox = Path(tempfile.mkdtemp(prefix="selfheal-verifier-"))
    try:
        outcome = await run_claude(
            build_verifier_launch(
                spec=spec,
                rerun_output=rerun_output,
                diff=diff,
                red_evidence_present=bool(repair.red_evidence),
                cwd=sandbox,
                limits=context.config.limits,
            ),
            claude_bin=context.config.claude_bin,
        )
    finally:
        try:
            shutil.rmtree(sandbox)
        except OSError as exc:
            # Cleanup must not fail a run, but a recurring leak must be seen
            # (the worktree-cleanup convention).
            logger.warning(
                "verifier_sandbox_cleanup_failed",
                sandbox=str(sandbox),
                detail=str(exc),
            )
    return _parse_verdict(outcome.result_text if outcome.ok else ""), outcome


def _parse_verdict(result_text: str) -> Verdict:
    """Anything we cannot read as an explicit green is RED (fail-closed)."""
    try:
        payload = json.loads(result_text)
    except json.JSONDecodeError:
        logger.warning("verifier_verdict_unparseable")
        return "red"
    if isinstance(payload, dict) and payload.get("verdict") == "green":
        return "green"
    return "red"


async def _demote(context: _RunContext, repair: QueuedRepair, attempts: int) -> None:
    """Two failures = forced demotion back to the queue (D21)."""
    context.tally.demoted += 1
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
    logger.info("repair_demoted", repair_id=repair.repair_id, attempts=attempts)


async def _main() -> None:
    parser = argparse.ArgumentParser(description="selfheal Saturday conductor")
    parser.add_argument(
        "--run-type", choices=("saturday", "manual"), default="saturday"
    )
    parser.add_argument("--skip-retro", action="store_true")
    args = parser.parse_args()
    setup_logging(json_logs=False)
    summary = await run_conductor(
        ConductorConfig(
            run_type=args.run_type,
            triggered_by="timer" if args.run_type == "saturday" else "owner",
            skip_retro=args.skip_retro,
        )
    )
    print(
        f"run {summary.run_id}: {summary.status} — planned {summary.planned}, "
        f"done {summary.done}, skipped {summary.skipped}, "
        f"doors={summary.doors}, cost=${summary.cost_usd:.2f} "
        f"(retro ${summary.retro_cost_usd:.2f})"
    )


if __name__ == "__main__":
    asyncio.run(_main())
