"""The deterministic conductor — the repair machine's runtime (design §3-G).

Every mechanical guarantee lives HERE, in code, never in a model's
compliance: the limits, the run lock, the leases, merge-one-at-a-time, the
honest remainder, and the breaker. Models only propose diffs and verdicts.

Order of business each run: refresh the estate registry, run the Saturday
works (retro, mock-sync, checkup), then — only if the doors are open and the
owner is not working in the checkout — the repair loop. Today
`state.doors = closed`, so the repair loop is dormant end-to-end and the
works are the only live workload (D27.2).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from contextlib import ExitStack
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.archive import (
    archive_open_repair_records,
    dump_selfheal_db,
    prune_dumps,
)
from tooling.selfheal.backfill_metrics import default_project_dirs
from tooling.selfheal.checker import run_checker
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.db.pool import open_selfheal_pool
from tooling.selfheal.engine.claude_proc import (
    ClaudeOutcome,
    run_claude,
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
    build_checkup_launch,
    build_fixer_launch,
    build_mock_sync_launch,
    build_retro_launch,
    build_verifier_launch,
    parse_json_result,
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
from tooling.selfheal.miner import mine_window
from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.packages import propose_updates, refresh_package_registry
from tooling.selfheal.retro import demote_veto_patterns, stamp_outcomes
from tooling.selfheal.seed_estate import seed_estate
from tooling.selfheal.store import (
    AttemptResult,
    LimitHit,
    RepairSeed,
    RunResult,
    RunRowStatus,
    SelfhealStore,
    Verdict,
)

logger = structlog.get_logger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[3]
_PROBE_RERUN_TIMEOUT_S = 600
#: The living miner's trailing window (a week plus a day of overlap).
_MINER_WINDOW_DAYS = 8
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
    skip_works: bool = False
    skip_estate_refresh: bool = False
    backups_dir: Path = _REPO_ROOT / "tooling/selfheal/backups"
    projects_dir: Path = Path.home() / ".claude" / "projects"
    plugins_dir: Path = Path.home() / ".claude" / "plugins"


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
    works_cost_usd: float = 0.0
    demoted: int = 0


@dataclass(slots=True)
class _Tally:
    """Mutable run accounting shared by the concurrent fixer tasks.

    `cost_usd`/`tokens` count the REPAIR LOOP only — that is what the frozen
    `run_budget_usd` cap meters. The WORKS spend (retro, mock-sync, checkup)
    is tracked separately and added on top at `finish_run`: full visibility
    without silently halving Saturday's repair capacity (a live retro alone
    costs ~$4.68 of the $10 cap).
    """

    cost_usd: float = 0.0
    tokens: int = 0
    works_cost_usd: float = 0.0
    works_tokens: int = 0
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
        """The whole run's spend: repair loop + works (see class docstring)."""
        return self.cost_usd + self.works_cost_usd

    @property
    def total_tokens(self) -> int:
        """The whole run's tokens: repair loop + works."""
        return self.tokens + self.works_tokens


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
        # fires (run_claude, _run_works, _rerun_probe do); only the wall-clock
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
                # The run row carries the WHOLE spend (repairs + works);
                # meta.works_cost_usd shows how much of it was the works.
                tokens=tally.total_tokens,
                cost_usd=tally.total_cost_usd,
                meta={
                    "doors": tally.doors,
                    "breaker_tripped": tally.breaker_tripped,
                    "works_cost_usd": tally.works_cost_usd,
                    # kept for continuity with the ф3 run rows
                    "retro_cost_usd": tally.works_cost_usd,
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
        await _close_out(config, store, pool)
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
        works_cost_usd=tally.works_cost_usd,
        demoted=tally.demoted,
    )


async def _close_out(
    config: ConductorConfig, store: SelfhealStore, pool: asyncpg.Pool
) -> None:
    """Preserve the evidence after the run row is closed.

    Runs AFTER `finish_run` on every exit path, each step guarded on its own:
    the run row is already honest, and no backup failure may rewrite it.
    """
    try:
        await archive_open_repair_records(
            pool,
            store,
            projects_dir=config.projects_dir,
            backups_dir=config.backups_dir,
        )
    except Exception:
        logger.exception("records_archive_failed")
    try:
        await asyncio.to_thread(
            dump_selfheal_db,
            backups_dir=config.backups_dir,
            now=datetime.now(UTC),
        )
        await asyncio.to_thread(prune_dumps, config.backups_dir)
    except Exception:
        logger.exception("db_dump_failed")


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
    doors = await store.get_state("doors") or "unset"

    # Deterministic legs ALWAYS run — they cost nothing but time, and their
    # findings are what the (doors-gated) repair loop will later work on.
    now = datetime.now(UTC)
    await refresh_package_registry(
        pool,
        store,
        plugins_dir=config.plugins_dir,
        projects_dir=config.projects_dir,
        claude_bin=config.claude_bin,
        run_id=run_id,
    )
    await propose_updates(
        pool,
        store,
        plugins_dir=config.plugins_dir,
        run_id=run_id,
        doors=doors,
        claude_bin=config.claude_bin,
        backups_dir=config.backups_dir,
    )
    await run_checker(
        pool,
        store,
        repo_root=config.repo_root,
        run_id=run_id,
        today=now.date(),
    )
    await mine_window(
        pool,
        store,
        project_dirs=default_project_dirs(config.projects_dir),
        since=now - timedelta(days=_MINER_WINDOW_DAYS),
        run_id=run_id,
        repo_root=config.repo_root,
    )

    # The LLM legs are the only ones that spend money, so they are what
    # `skip_works` gates.
    if not config.skip_works:
        await _run_works(config, store, pool, run_id, tally)

    stamps = await stamp_outcomes(pool, store, repo_root=config.repo_root, now=now)
    demoted = await demote_veto_patterns(pool, store)
    logger.info(
        "retro_stamps_recorded",
        holding=stamps.holding,
        recurred=stamps.recurred,
        veto_demotions=len(demoted),
    )

    tally.doors = doors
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


# --- Saturday works (ф4) --------------------------------------------------
# Proposal rows the retro reasons over, and the stage medians that tell it
# where the time actually goes.
_DIGEST_ROWS = """\
SELECT id, repair_class, red_evidence FROM repairs
WHERE status = 'proposal' ORDER BY id
"""

_DIGEST_MEDIANS = """\
SELECT meta ->> 'stage' AS stage, name,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY value) AS median
FROM metrics
WHERE scope = 'session' AND value IS NOT NULL AND meta ? 'stage'
GROUP BY 1, 2 ORDER BY 1, 2
"""

_DIGEST_MAX_ROWS = 100
_DIGEST_MAX_CHARS = 500


def build_retro_digest(
    rows: Sequence[asyncpg.Record], medians: Sequence[asyncpg.Record]
) -> str:
    """Render the retro's inputs, truncating HONESTLY (never silently)."""
    lines: list[str] = ["OBSERVATIONS (id | class | evidence):"]
    for row in rows[:_DIGEST_MAX_ROWS]:
        evidence = (row["red_evidence"] or "")[:_DIGEST_MAX_CHARS]
        lines.append(f"{row['id']} | {row['repair_class']} | {evidence}")
    if len(rows) > _DIGEST_MAX_ROWS:
        lines.append(f"... and {len(rows) - _DIGEST_MAX_ROWS} more rows")
    if not rows:
        lines.append("(none)")

    lines.append("")
    lines.append("STAGE MEDIANS (stage | metric | median):")
    for row in medians:
        lines.append(f"{row['stage']} | {row['name']} | {row['median']}")
    if not medians:
        lines.append("(none)")
    return "\n".join(lines)


async def _ingest_retro(
    store: SelfhealStore, items: list[dict[str, object]], run_id: int
) -> int:
    """Retro proposals become PROPOSAL rows — the owner's queue, not edits."""
    written = 0
    for index, item in enumerate(items):
        evidence = f"{item.get('title', 'untitled')}: {item.get('proposal', '')}"
        inserted = await store.insert_repair_seed(
            RepairSeed(
                seed_key=f"retro-{run_id}-{index}",
                found_by=FoundBy.SELF_REVIEW,
                repair_class="retro_proposal",
                red_evidence=evidence,
                status=RepairStatus.PROPOSAL,
                meta={
                    "run_id": run_id,
                    "dimension": item.get("dimension"),
                    "evidence_ids": item.get("evidence_ids"),
                },
            )
        )
        if inserted is not None:
            written += 1
    return written


async def _ingest_mock_sync(
    store: SelfhealStore, items: list[dict[str, object]], run_id: int
) -> int:
    """Mock-drift findings become proposal rows; the agent never edits mocks."""
    written = 0
    for index, item in enumerate(items):
        evidence = (
            f"{item.get('kind', 'mock drift')}: {item.get('detail', '')} "
            f"({item.get('file', 'unknown file')})"
        )
        inserted = await store.insert_repair_seed(
            RepairSeed(
                seed_key=f"mocksync-{run_id}-{index}",
                found_by=FoundBy.CHECKER,
                repair_class="mock_drift",
                red_evidence=evidence,
                status=RepairStatus.PROPOSAL,
                meta={"run_id": run_id, "file": item.get("file")},
            )
        )
        if inserted is not None:
            written += 1
    return written


async def _ingest_checkup(
    store: SelfhealStore, items: list[dict[str, object]], run_id: int
) -> int:
    """`/checkup` is the SECOND unused-signal: metrics only, no proposals."""
    now = datetime.now(UTC)
    for item in items:
        await store.insert_metric(
            scope="artifact",
            name="checkup_unused",
            value=1,
            recorded_at=now,
            meta={
                "source": "checkup",
                "run_id": run_id,
                "artifact": item.get("artifact"),
                "signal": item.get("signal"),
            },
        )
    return len(items)


async def _run_works(
    config: ConductorConfig,
    store: SelfhealStore,
    pool: asyncpg.Pool,
    run_id: int,
    tally: _Tally,
) -> None:
    """Run the three Saturday works; each failure DEGRADES, never kills the run.

    The works are unprivileged readers of foreign text; this conductor holds
    the DB rights and moves their sanitized output mechanically (C2 split).
    """
    digest = build_retro_digest(
        await pool.fetch(_DIGEST_ROWS), await pool.fetch(_DIGEST_MEDIANS)
    )
    legs = (
        (
            "retro",
            build_retro_launch(
                digest, repo_root=config.repo_root, limits=config.limits
            ),
            _ingest_retro,
        ),
        (
            "mock_sync",
            build_mock_sync_launch(repo_root=config.repo_root, limits=config.limits),
            _ingest_mock_sync,
        ),
        (
            "checkup",
            build_checkup_launch(repo_root=config.repo_root, limits=config.limits),
            _ingest_checkup,
        ),
    )
    for name, launch, ingest in legs:
        logger.info("work_started", work=name)
        outcome = await run_claude(launch, claude_bin=config.claude_bin)
        # Works spend is recorded ON TOP of the repair budget (split
        # accounting): it is visible, but it never eats Saturday's capacity.
        tally.works_cost_usd += outcome.cost_usd
        tally.works_tokens += outcome.tokens
        if outcome.session_id is not None:
            # Persistence, not auto-resume: the owner can `claude -p -r <id>`.
            await store.merge_run_meta(
                run_id, {f"{name}_session_id": outcome.session_id}
            )
        if not outcome.ok:
            logger.warning("work_failed", work=name, error=outcome.error)
            continue
        written = await ingest(store, parse_json_result(outcome.result_text), run_id)
        logger.info(
            "work_completed",
            work=name,
            written=written,
            cost_usd=outcome.cost_usd,
        )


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
        if fixer.session_id is not None:
            # Persistence, not auto-resume (Clarify 11): the owner can reopen
            # a failed attempt with `claude -p -r <id>`.
            await context.store.merge_repair_meta(
                repair.repair_id, {"fixer_session_id": fixer.session_id}
            )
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
    if result.returncode != 0:
        # An empty string from a FAILED diff reads to the verifier exactly
        # like a genuine no-op fix (deterministic red) — leave a trace that
        # distinguishes the infrastructure failure from the honest empty.
        logger.warning(
            "branch_diff_failed",
            branch=branch,
            returncode=result.returncode,
            stderr=result.stderr[:500],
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
    if outcome.session_id is not None:
        # Persistence, not auto-resume (Clarify 11).
        await context.store.merge_repair_meta(
            repair.repair_id, {"verifier_session_id": outcome.session_id}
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
    parser.add_argument("--skip-works", action="store_true")
    args = parser.parse_args()
    setup_logging(json_logs=False)
    summary = await run_conductor(
        ConductorConfig(
            run_type=args.run_type,
            triggered_by="timer" if args.run_type == "saturday" else "owner",
            skip_works=args.skip_works,
        )
    )
    print(
        f"run {summary.run_id}: {summary.status} — planned {summary.planned}, "
        f"done {summary.done}, skipped {summary.skipped}, "
        f"doors={summary.doors}, cost=${summary.cost_usd:.2f} "
        f"(works ${summary.works_cost_usd:.2f})"
    )


if __name__ == "__main__":
    asyncio.run(_main())
