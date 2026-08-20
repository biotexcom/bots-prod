"""The deterministic conductor — the repair machine's runtime (design §3-G).

Every mechanical guarantee lives HERE, in code, never in a model's
compliance: the limits, the run lock, the leases, merge-one-at-a-time, the
honest remainder, and the breaker. Models only propose diffs and verdicts.

Order of business each run: reap what a dead predecessor left behind; then,
ONLY while the doors are open (a dormant run spawns no fixers, so probing the
fixer launch path would be noise), ask the two CHEAP questions first (does
the owner hold the checkout, is the launch path even alive) and defer the
whole run if either says no; then refresh the estate registry, run the
Saturday works (retro, mock-sync, checkup), then — the doors and the claim
still holding — the repair loop. The cheap gates come first because run 72
paid $6.73 for the works and only then discovered it could repair nothing.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import tempfile
from collections import Counter
from collections.abc import AsyncIterator, Coroutine, Mapping, Sequence
from contextlib import ExitStack, asynccontextmanager
from dataclasses import dataclass, field, replace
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
from tooling.selfheal.checker import find_unreported_runs, run_checker
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.db.pool import open_selfheal_pool
from tooling.selfheal.engine.batteries import (
    BatteryEntry,
    load_manifest,
    sweep_all_batteries,
)
from tooling.selfheal.engine.claude_proc import (
    ClaudeOutcome,
    is_env_death,
    run_claude,
)
from tooling.selfheal.engine.env_deaths import note_env_death
from tooling.selfheal.engine.home_estate import (
    HomeContext,
    rerun_probe,
    run_home_skill_repairs,
)
from tooling.selfheal.engine.hook_repair import (
    battery_refusal,
    refuse_live_hook_edit,
    settle_landed_hook,
    shadow_lane_repair,
    stamp_shadow_install,
)
from tooling.selfheal.engine.interlocks import (
    DEFAULT_LOCK_PATH,
    RETRY_SCHEDULED_AT_KEY,
    RunLockHeldError,
    load_door_map,
    may_schedule_retry,
    next_retry_at,
    owner_claim_state,
    schedule_retry,
)
from tooling.selfheal.engine.interlocks import run_lock as acquire_run_lock
from tooling.selfheal.engine.janitor import run_janitor
from tooling.selfheal.engine.launchers import (
    VERIFIER_MODEL,
    FixerLane,
    PrescriptionFacts,
    build_already_satisfied_launch,
    build_fixer_launch,
    build_verifier_launch,
    parse_satisfied,
    parse_verdict,
    second_opinion_model,
)
from tooling.selfheal.engine.limits import FROZEN_LIMITS, EngineLimits
from tooling.selfheal.engine.preflight import run_preflight
from tooling.selfheal.engine.repair_queue import (
    ProbeSpec,
    QueuedRepair,
    SkippedRepair,
    battery_lease_root,
    conflict_paths,
    fetch_artifact_registry,
    fetch_open_repairs,
    grant_roots,
    parse_probe,
    paths_report,
    shadow_lease_roots,
    split_ready,
)
from tooling.selfheal.engine.scheduler import run_ready_queue
from tooling.selfheal.engine.shadow import (
    ingest_shadow_events,
    settle_shadow_ladders,
)
from tooling.selfheal.engine.trial import close_trial, open_trial_if_owed
from tooling.selfheal.engine.works import run_works
from tooling.selfheal.engine.worktrees import (
    branch_for_fixer,
    cherry_pick_into,
    cherry_pick_into_master,
    commits_ahead,
    create_fixer_worktree,
    remove_fixer_worktree,
    validate_diff_scope,
)
from tooling.selfheal.home_files import HOME_CLAUDE_DIR
from tooling.selfheal.miner import mine_window
from tooling.selfheal.model import CloseLabel, FoundBy, RepairStatus
from tooling.selfheal.packages import propose_updates, refresh_package_registry
from tooling.selfheal.retro import (
    BREAKER_QUALITY_FAILURES_7D,
    BREAKER_WINDOW_DAYS,
    breaker_leg_b,
    demote_veto_patterns,
    expire_stale_rows,
    stamp_outcomes,
)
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
#: How often the run stamps `runs.heartbeat_at` while it works.
_HEARTBEAT_S = 60
#: The living miner's trailing window (a week plus a day of overlap).
_MINER_WINDOW_DAYS = 8
_PROVISIONAL_USES = 3
#: How many INFRA failures one repair may re-run through without spending an
#: attempt. Small on purpose: the two-attempt cap measures how often the
#: machine tried and was wrong, and an unjudged round proves nothing either
#: way — but an uncapped free lane would let a broken box grind one row until
#: the wall clock stops the run.
INFRA_RETRIES_PER_REPAIR = 2
#: How much of the pre-check's quoted proof the closed row keeps. The
#: quote IS the close reason, so it has to be readable months later.
_SATISFIED_EVIDENCE_BYTES = 2_000

# Closed sets (repo norm: StrEnum/Literal, never a bare str). The DB-mirroring
# sets live in store.py next to the writes; `skipped_lock_held` never reaches
# the DB — that run opens no row — so only the summary type carries it.
RunStatus = Literal[
    "completed", "failed", "timeout", "budget_stop", "deferred", "skipped_lock_held"
]
#: Why a front gate stopped the run before the works/repair loop spent
#: anything — the probe itself may cost cents (design ee25a8030 §4.2).
DeferReason = Literal["owner_claim_live", "preflight_dead", "preflight_rate_limited"]


@dataclass(frozen=True, slots=True)
class ConductorConfig:
    """Every knob one run needs; defaults are the production values."""

    run_type: str
    triggered_by: str
    limits: EngineLimits = FROZEN_LIMITS
    repo_root: Path = _REPO_ROOT
    claude_bin: str = "claude"
    lock_path: Path = DEFAULT_LOCK_PATH
    skip_works: bool = False
    #: Which Saturday works run when they run at all. A manual re-equip pass
    #: wants ONLY the retro (parked rows get advanced) without paying for
    #: mock-sync + checkup every time (owner 2026-08-03).
    works_legs: tuple[str, ...] = ("retro", "mock_sync", "checkup")
    skip_estate_refresh: bool = False
    backups_dir: Path = _REPO_ROOT / "tooling/selfheal/backups"
    #: Mechanical gates, run in the fixer's worktree AFTER the battery and
    #: BEFORE the verifier (repair 1314): the deterministic suite is the
    #: acceptor's floor — every APR system with an executable oracle makes
    #: tests the final acceptor and confines the LLM judge to what no test
    #: can see (SWE-bench / Aider / AutoCodeRover / Agentless; research
    #: 2026-08-20). A red here auto-rejects without paying the judge, and
    #: its tail is the retry's feedback. None disables (test sandboxes).
    gates_cmd: tuple[str, ...] | None = (
        "uv",
        "run",
        "pytest",
        "tests/",
        "-q",
        "--no-header",
    )
    #: The out-of-repo estate: what the seeder registers and what the home
    #: lane's witness hashes. ONE value, so those two can never disagree
    #: about which tree they are talking about.
    home_dir: Path = HOME_CLAUDE_DIR
    projects_dir: Path = HOME_CLAUDE_DIR / "projects"
    plugins_dir: Path = HOME_CLAUDE_DIR / "plugins"


@dataclass(frozen=True, slots=True)
class AttemptOutcome:
    """How one fixer+verifier round ended (design ee25a8030 §4.3).

    FOUR states, not two. An ENV DEATH is neither a fix nor a failed attempt —
    the machine never got to try, so nothing is recorded against the row. An
    INFRA failure is its near twin one step later: the fixer ran, but the
    ENGINE's own plumbing broke before anything could be judged (a diff git
    would not compute), so the round says nothing about the work and must not
    spend one of the two attempts. Kubernetes' podFailurePolicy draws the same
    line — `Ignore` leaves the backoff counter alone, `Count` raises it, and
    the split is by the CAUSE of the failure, not by the fact of one.
    """

    kind: Literal["done", "failed", "env_death", "infra"]
    verdict_reason: str | None = None

    def __post_init__(self) -> None:
        # The reason is the verifier's refusal — it exists only on "failed"
        # (the AttemptResult cross-field precedent, post-work type review).
        if self.verdict_reason is not None and self.kind != "failed":
            msg = f"verdict_reason demands kind='failed', got {self.kind!r}"
            raise ValueError(msg)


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
    #: Why a front gate stopped the run before the works/repair loop spent
    #: anything (the probe itself may cost cents); None on a run that got
    #: through (design ee25a8030 §4.2).
    deferred_reason: DeferReason | None = None
    deferred_detail: str = ""


@dataclass(slots=True)
class _Tally:
    """Mutable run accounting shared by the concurrent fixer tasks.

    `cost_usd`/`tokens` count the repair loop PLUS the preflight probe's few
    cents (`_front_gates` charges the probe here — it is the loop's
    gatekeeper) — that is what the frozen `run_budget_usd` cap meters. The
    WORKS spend (retro, mock-sync, checkup) and the HOME-skill lane's spend
    are tracked separately and added on top at `finish_run`: full visibility
    without silently halving Saturday's repair capacity (a live retro alone
    costs ~$4.68 of the $10 cap).
    """

    cost_usd: float = 0.0
    tokens: int = 0
    works_cost_usd: float = 0.0
    works_tokens: int = 0
    #: The out-of-repo skill lane, metered by `home_skill_budget_usd` alone.
    home_cost_usd: float = 0.0
    home_tokens: int = 0
    done: int = 0
    planned: int = 0
    skipped: int = 0
    demoted: int = 0
    #: Findings the weekly battery sweep opened — part of "the run did
    #: something", so it feeds the report flag (T18).
    sweep_findings: int = 0
    #: Shadow-ladder state changes this run made (kill / promote / enforce /
    #: park). They feed `did_something` (C11): a Saturday whose only work was
    #: moving a candidate up a rung still owes the owner that line, and the
    #: transition has already cleared the row's `reported_at` to make room.
    shadow_transitions: int = 0
    #: Candidates INSTALLED this run. They count in `done` (C12 — the honest
    #: remainder `planned = done + skipped + demoted + open` has no other
    #: bucket for them); this carries the distinction into the run meta.
    shadowed: int = 0
    limit_hit: LimitHit | None = None
    breaker_tripped: bool = False
    doors: str = "closed"
    #: Environment deaths since the last REAL attempt outcome — the run-level
    #: fuse (design ee25a8030 §4.3). Move it ONLY through `note_env_death` /
    #: `note_real_outcome` below — a bare `+=`/`= 0` at a call site is how one
    #: lane forgets the reset (the home lane did, post-work review).
    env_deaths_in_a_row: int = 0
    #: Repairs whose processing CRASHED outside the tri-state outcome (a bug,
    #: a dead DB) — the scheduler absorbs the exception to keep draining, so
    #: this count is what keeps the run row honest (post-work review).
    crashed: int = 0
    #: Set when a FRONT GATE stopped the run before it touched the works or
    #: the repair loop (design ee25a8030 §4.2) — the probe itself may still
    #: have cost cents; the pair rides into the run row's meta so the report
    #: says why.
    deferred_reason: DeferReason | None = None
    deferred_detail: str = ""
    #: Set while `state.trial_runs_left > 0`: green repairs land HERE and
    #: master is never touched (D27.2).
    trial_root: Path | None = None
    trial_branch: str | None = None

    def charge(self, *, cost_usd: float, tokens: int) -> None:
        self.cost_usd += cost_usd
        self.tokens += tokens

    def charge_home(self, *, cost_usd: float, tokens: int) -> None:
        """The home lane's twin of `charge` — cost and tokens move TOGETHER.

        The pairing is the invariant; two loose `+=` statements at a call
        site can update one and forget the other (step-6 review, type-design
        finding 3).
        """
        self.home_cost_usd += cost_usd
        self.home_tokens += tokens

    def note_env_death(self) -> int:
        """Count one environment death; returns the consecutive total."""
        self.env_deaths_in_a_row += 1
        return self.env_deaths_in_a_row

    def note_real_outcome(self) -> None:
        """A real attempt outcome anywhere proves the environment alive.

        BOTH lanes must call this — increment and reset are a pair, exactly
        like `charge`'s cost/tokens pairing above (post-work type review: the
        home lane had the increment and not the reset, so two non-consecutive
        deaths could blow the consecutive-deaths fuse).
        """
        self.env_deaths_in_a_row = 0

    @property
    def total_cost_usd(self) -> float:
        """The run's whole spend: repair loop + works + the home lane."""
        return self.cost_usd + self.works_cost_usd + self.home_cost_usd

    @property
    def total_tokens(self) -> int:
        """The run's whole token draw: repair loop + works + the home lane."""
        return self.tokens + self.works_tokens + self.home_tokens

    @property
    def did_something(self) -> bool:
        """Anything the owner should see? A SKIP still owes an explanation.

        A DEFERRAL counts even though every counter is zero: "Saturday spent
        nothing and here is why" is exactly the news the owner needs, and
        without this line the deferred run would close with the flag down.
        """
        if self.deferred_reason is not None:
            return True
        return (
            self.planned
            + self.skipped
            + self.demoted
            + self.sweep_findings
            + self.shadow_transitions
        ) > 0


@dataclass(frozen=True, slots=True)
class _RunContext:
    """Everything a single repair attempt needs, assembled once per run."""

    config: ConductorConfig
    store: SelfhealStore
    pool: asyncpg.Pool
    run_id: int
    tally: _Tally
    #: Doors + registry feed `grant_roots`: a prescription naming paths
    #: inside OTHER registered open-door artifacts widens the fixer's lease
    #: (run 20: repairs 19/232 were fenced out of their own work orders).
    doors: Mapping[str, str] = field(default_factory=dict)
    registry: Mapping[str, tuple[str | None, str | None]] = field(default_factory=dict)
    #: The battery manifest, read ONCE per run. Its `shadow` flag is the one
    #: predicate the lane is decided by, so carrying it here keeps the lease,
    #: the prompts and the landing check reading the same answer all run.
    shadow_manifest: Mapping[str, BatteryEntry] = field(default_factory=dict)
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
    # BEFORE this run opens its own row, and always under the run lock: what
    # the janitor finds cannot belong to a live conductor (design ee25a8030 §4.4).
    await run_janitor(pool, store, repo_root=config.repo_root)
    run_id = await store.insert_run(
        run_type=config.run_type, triggered_by=config.triggered_by
    )
    structlog.contextvars.bind_contextvars(run_id=run_id)
    logger.info("engine_run_started", run_type=config.run_type)
    tally = _Tally()
    status: RunRowStatus = "completed"
    try:
        async with (
            _heartbeat(store, run_id),
            asyncio.timeout(config.limits.run_wall_clock_s),
        ):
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
        try:
            # The breaker's ONE leg, on EVERY exit path: reverts this run
            # itself produced (`settle_landed_hook`) count the same Saturday.
            await _evaluate_breaker_leg_b(store, pool, run_id, tally)
        except Exception:
            logger.exception("breaker_leg_b_failed")
        try:
            await close_trial(config, store, run_id, tally)
        except Exception:
            logger.exception("trial_close_failed")
        status = _final_status(status, tally)
        try:
            await _finish_run_row(store, run_id, status, tally)
        except Exception:
            # The one formerly-unguarded write in this finally: a DB error
            # here must not also cost `_close_out` (the evidence keepers).
            # The row stays `running`; the checker's stale-running escalation
            # is the backstop that makes that visible.
            logger.exception("run_close_failed")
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
        deferred_reason=tally.deferred_reason,
        deferred_detail=tally.deferred_detail,
    )


@asynccontextmanager
async def _heartbeat(store: SelfhealStore, run_id: int) -> AsyncIterator[None]:
    """Stamp `runs.heartbeat_at` every minute so a dead run is reapable."""

    async def _beat() -> None:
        while True:
            await asyncio.sleep(_HEARTBEAT_S)
            await store.beat_run(run_id)

    task = asyncio.create_task(_beat(), name=f"selfheal-heartbeat-{run_id}")
    task.add_done_callback(_log_heartbeat_death)
    try:
        yield
    finally:
        task.cancel()


def _log_heartbeat_death(task: asyncio.Task[None]) -> None:
    """Supervision, never fire-and-forget: a dead beat must be visible."""
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        # exc_info, not str(exc): a done-callback runs outside any `except`
        # block, so `logger.exception` would find no active exception and
        # the traceback would be lost (post-work review). The janitor's PID
        # check — not this heartbeat — is what reaping stands on, so a dead
        # beat is survivable and is not respawned.
        logger.warning("heartbeat_task_died", exc_info=exc)


async def _evaluate_breaker_leg_b(
    store: SelfhealStore, pool: asyncpg.Pool, run_id: int, tally: _Tally
) -> None:
    """Count this week's quality failures; close the doors at the threshold.

    The metric is recorded EVERY run, trip or not, so the trend is readable
    before the breaker ever fires. The reason NAMES the counted ids: the owner
    must be able to audit a trip in one query, and reopening stays his alone.
    """
    count, ids = await breaker_leg_b(pool, now=datetime.now(UTC))
    await store.insert_metric(
        scope="estate",
        name="breaker_leg_b_count",
        value=float(count),
        recorded_at=datetime.now(UTC),
        meta={"repair_ids": list(ids), "run_id": run_id},
    )
    if count < BREAKER_QUALITY_FAILURES_7D or tally.doors != "open":
        return
    tally.breaker_tripped = True
    await store.set_state(
        "doors",
        "closed",
        reason=(
            f"breaker leg B: {count} quality failures in "
            f"{BREAKER_WINDOW_DAYS}d (repairs {list(ids)})"
        ),
        changed_by=f"run-{run_id}",
    )
    logger.warning("breaker_tripped", leg="b", count=count, repair_ids=list(ids))


async def _finish_run_row(
    store: SelfhealStore, run_id: int, status: RunRowStatus, tally: _Tally
) -> None:
    """Close the run row with its honest remainder (extracted for the guard)."""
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
            # "the run did something" — anything that produced a row the
            # owner should see. A literally empty Saturday raises nothing.
            report_pending=tally.did_something,
            meta={
                **(
                    {"trial": True, "trial_branch": tally.trial_branch}
                    if tally.trial_branch
                    else {}
                ),
                **(
                    {
                        "deferred_reason": tally.deferred_reason,
                        "deferred_detail": tally.deferred_detail,
                    }
                    if tally.deferred_reason
                    else {}
                ),
                "doors": tally.doors,
                "breaker_tripped": tally.breaker_tripped,
                "works_cost_usd": tally.works_cost_usd,
                # kept for continuity with the ф3 run rows
                "retro_cost_usd": tally.works_cost_usd,
                "home_skill_cost_usd": tally.home_cost_usd,
                # attempted-and-failed-out is part of the honest
                # remainder: planned = done + skipped + demoted + open.
                "demoted": tally.demoted,
                # Zero stays OFF the meta (the `crashed` precedent): a run that
                # touched no ladder says nothing about ladders.
                **(
                    {"shadow_transitions": tally.shadow_transitions}
                    if tally.shadow_transitions
                    else {}
                ),
                **({"shadowed": tally.shadowed} if tally.shadowed else {}),
                **({"crashed": tally.crashed} if tally.crashed else {}),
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


def _final_status(status: RunRowStatus, tally: _Tally) -> RunRowStatus:
    if status == "failed":
        return status
    if tally.crashed:
        # A repair crashed outside its tri-state outcome — the queue drained
        # on, but this run must not read as a clean Saturday.
        return "failed"
    if tally.limit_hit == "time":
        return "timeout"
    if tally.limit_hit == "budget":
        return "budget_stop"
    if tally.limit_hit == "env":
        # The environment died under the run — that is a FAILED Saturday, not
        # a completed one with a small remainder.
        return "failed"
    if tally.deferred_reason is not None:
        return "deferred"
    return "completed"


async def _front_gates(
    config: ConductorConfig, tally: _Tally
) -> tuple[DeferReason, str] | None:
    """The two cheap questions, asked BEFORE anything is spent (design ee25a8030 §4.2).

    Both finish in seconds: the claim probe is a subprocess and the preflight
    is one turn for cents. Run 72 paid $6.73 for the works legs and only then
    hit the owner-claim interlock — that money bought nothing.
    """
    claim = await asyncio.to_thread(owner_claim_state, config.repo_root)
    if claim == "foreign-live":
        return "owner_claim_live", "the owner's session holds the checkout"
    logger.info("preflight_started")
    verdict, outcome = await run_preflight(
        repo_root=config.repo_root, claude_bin=config.claude_bin
    )
    # The probe is the repair loop's gatekeeper, so its cents belong to the
    # loop's tally like any other subprocess the loop caused.
    tally.charge(cost_usd=outcome.cost_usd, tokens=outcome.tokens)
    logger.info("preflight_completed", kind=verdict.kind)
    if verdict.kind == "ok":
        return None
    reason: DeferReason = (
        "preflight_dead" if verdict.kind == "dead" else "preflight_rate_limited"
    )
    return reason, verdict.detail


async def _defer_run(
    config: ConductorConfig,
    store: SelfhealStore,
    run_id: int,
    tally: _Tally,
    reason: DeferReason,
    detail: str,
) -> None:
    """Close this run unspent and — for a TIMER run only — arm one retry.

    A MANUAL run never schedules: the operator is at the keyboard, and the
    owner's drain sessions must keep behaving exactly as they did on
    2026-08-06/11 (they release the claim first, then run).
    """
    tally.deferred_reason = reason
    tally.deferred_detail = detail
    # No extra trim: `detail` is already capped upstream (preflight._classify
    # cuts at 500) and this line is what an operator greps for the deferral.
    logger.warning("run_deferred", reason=reason, detail=detail)
    if config.triggered_by != "timer":
        logger.info("retry_not_armed_manual_run", reason=reason)
        return
    now = datetime.now(UTC)
    if not may_schedule_retry(await store.get_state(RETRY_SCHEDULED_AT_KEY), now):
        logger.info("retry_already_armed", reason=reason)
        return
    when = next_retry_at(now, reason=reason)
    if await asyncio.to_thread(schedule_retry, run_id, when):
        await store.set_state(
            RETRY_SCHEDULED_AT_KEY,
            now.isoformat(),
            reason=f"deferred run {run_id}: {reason}",
            changed_by=f"run-{run_id}",
        )
        return
    # The weekly timer is the backstop, so a systemd refusal is a warning on
    # the row, never a failed run.
    await store.merge_run_meta(run_id, {"retry_schedule_failed": True})


async def _run_workload(
    config: ConductorConfig,
    store: SelfhealStore,
    pool: asyncpg.Pool,
    run_id: int,
    tally: _Tally,
) -> None:
    doors = await store.get_state("doors") or "unset"
    # Stamped the moment it is READ, not at the end of the happy path: the
    # defer branch below returns early, and run 76 printed the dataclass
    # default `doors=closed` at the owner while the state read `open` — a
    # false "the machine is stopped" in the one line he reads. One source of
    # truth for the summary, never a local default.
    tally.doors = doors
    if doors == "open":
        # ONLY with the doors open: a dormant run spawns no fixers, so
        # probing the fixer launch path would be pure noise.
        gate = await _front_gates(config, tally)
        if gate is not None:
            await _defer_run(config, store, run_id, tally, *gate)
            return
    if not config.skip_estate_refresh:
        # The refresh never touches the breaker's VALUE — seed_estate owns
        # only the row's existence (repair 1239).
        await seed_estate(
            pool,
            repo_root=config.repo_root,
            home=config.home_dir,
        )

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
    tally.sweep_findings += await find_unreported_runs(
        pool, store, run_id=run_id, now=now
    )
    # Deterministic and tokenless, so it runs on EVERY Saturday regardless of
    # the doors: silent hook corruption must surface even in a dormant week.
    _, sweep_findings = await sweep_all_batteries(
        store, repo_root=config.repo_root, run_id=run_id
    )
    tally.sweep_findings += sweep_findings
    # Step 3c — tokenless and git-free, so it sits OUTSIDE the doors gate with
    # the other deterministic legs (C10): the live shadows' numbers must stay
    # honest even in a dormant week.
    await _run_shadow_step(
        "ingest",
        ingest_shadow_events(
            _RunContext(
                config=config,
                store=store,
                pool=pool,
                run_id=run_id,
                tally=tally,
            )
        ),
        tally,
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
        await run_works(config, store, pool, run_id, tally)

    stamps = await stamp_outcomes(pool, store, repo_root=config.repo_root, now=now)
    demoted = await demote_veto_patterns(pool, store)
    expiry = await expire_stale_rows(pool, store, now=now)
    logger.info(
        "retro_stamps_recorded",
        holding=stamps.holding,
        recurred=stamps.recurred,
        veto_demotions=len(demoted),
        expired_obsolete=expiry.obsoleted,
        expired_rejected=expiry.rejected,
    )

    tally.doors = doors
    if tally.doors != "open":
        logger.info("repair_loop_skipped_doors_closed", doors=tally.doors)
        return
    claim = await asyncio.to_thread(owner_claim_state, config.repo_root)
    if claim == "foreign-live":
        logger.info("repair_loop_skipped_owner_live", claim=claim)
        return

    tally.trial_root, tally.trial_branch = await open_trial_if_owed(
        config, store, run_id
    )
    # Step 8a — INSIDE the doors + owner-claim gates (C10): every branch of the
    # settle leg that changes anything commits to master, so a kill or a
    # promotion is settled before new hook repairs launch.
    await _run_shadow_step(
        "settle",
        _settle_and_count(config, store, pool, run_id, tally),
        tally,
    )

    # This run got through, so no armed retry is owed: the ABSENCE of the key
    # is what "nothing is armed" means (design ee25a8030 §4.2).
    await store.clear_state(RETRY_SCHEDULED_AT_KEY)
    await _run_repair_loop(config, store, pool, run_id, tally)
    # AFTER the repair loop, inside the same doors + claim gates: the home
    # lane spends from its own cap, so a passport sweep can never eat the
    # budget Saturday's repo repairs are metered by.
    await _run_home_lane(config, store, pool, run_id, tally)


async def _run_shadow_step(
    name: str, coro: Coroutine[object, object, object], tally: _Tally
) -> None:
    """Run one shadow leg under the legs' SHARED failure contract.

    Both legs are guarded through here rather than through two inline
    try/excepts — not for size (`_run_workload` sits at 34 statements against
    a cap of 50) but because they share ONE contract, and a contract with two
    homes drifts: a shadow failure marks the run `failed` and is never allowed
    to mask the repair loop's own outcome (design §4.5, closing line).
    """
    try:
        await coro
    except Exception:
        # `crashed` is the counter `_final_status` reads to mark the run
        # `failed` — which is exactly the contract: a shadow failure is a
        # failed Saturday, and it still never masks the repair loop's outcome.
        logger.exception("shadow_leg_failed", leg=name)
        tally.crashed += 1


async def _settle_and_count(
    config: ConductorConfig,
    store: SelfhealStore,
    pool: asyncpg.Pool,
    run_id: int,
    tally: _Tally,
) -> None:
    """Run the settle leg and fold its counters into the run's accounting."""
    summary = await settle_shadow_ladders(
        _RunContext(
            config=config,
            store=store,
            pool=pool,
            run_id=run_id,
            tally=tally,
        )
    )
    tally.shadow_transitions += summary.transitions


async def _run_home_lane(
    config: ConductorConfig,
    store: SelfhealStore,
    pool: asyncpg.Pool,
    run_id: int,
    tally: _Tally,
) -> None:
    """Drive the out-of-repo skill lane and fold its counts into the tally."""
    summary = await run_home_skill_repairs(
        HomeContext(
            config=config,
            store=store,
            pool=pool,
            run_id=run_id,
            tally=tally,
            home=config.home_dir,
        )
    )
    # One vocabulary for the honest remainder: home work counts in the same
    # planned/done/skipped/demoted the owner already reads.
    tally.planned += summary.planned
    tally.done += summary.done
    tally.skipped += summary.skipped
    tally.demoted += summary.demoted
    if summary.planned:
        await store.merge_run_meta(run_id, {"home_skill_planned": summary.planned})


async def _run_repair_loop(
    config: ConductorConfig,
    store: SelfhealStore,
    pool: asyncpg.Pool,
    run_id: int,
    tally: _Tally,
) -> None:
    """Work the queue in PASSES until nothing new becomes workable.

    One pass was one run's worth of work, and that made a CHAIN cost a run
    per link: a part whose predecessor landed minutes earlier still read as
    "waiting" from the single queue read at the top, so it waited a week.
    Two three-link chains were sitting in the queue on 2026-08-17 — an
    evening's work spread across three Saturdays by nothing but read order.

    So the queue is re-read after each pass and whatever the last pass FREED
    is worked now. The caps are unchanged and bind across all passes
    together: `repairs_per_run` on how many rows a run may touch, the budget
    and the wall clock through `tally.limit_hit`. The loop ends when a pass
    frees nothing new, which it must — every pass either works at least one
    row it has never worked, or breaks.
    """
    doors = await load_door_map(store)
    # The manifest's flagged set is read ONCE (it is a file, and a run does
    # not rewrite it); the `shadowing` COUNT is re-read every pass, because a
    # hook repair landing in this run takes one of those live slots.
    shadow_manifest = await asyncio.to_thread(_read_shadow_manifest, config.repo_root)
    shadow_hooks = frozenset(
        path for path, entry in shadow_manifest.items() if entry.shadow
    )
    context = _RunContext(
        config=config,
        store=store,
        pool=pool,
        run_id=run_id,
        tally=tally,
        doors=doors,
        registry=await fetch_artifact_registry(pool),
        shadow_manifest=shadow_manifest,
    )

    def lease_of(repair: QueuedRepair) -> frozenset[str]:
        return conflict_paths(repair, _grants_for(context, repair))

    async def work(repair: QueuedRepair, worker_n: int) -> None:
        try:
            await _process_repair(context, repair, worker_n)
        except Exception:
            # The scheduler's own catch would absorb this into a log line
            # that names only the worker slot; by then the run would finish
            # "completed" with the crash invisible (post-work review). Name
            # the repair here and count it, so `_final_status` reports an
            # honest "failed" while the queue still drains the other rows.
            tally.crashed += 1
            logger.exception(
                "repair_processing_crashed",
                repair_id=repair.repair_id,
                worker_n=worker_n,
            )

    def count_skipped(rest: Sequence[QueuedRepair]) -> None:
        # The honest remainder: what a limit stop left untouched.
        tally.skipped += len(rest)

    worked: set[int] = set()
    skipped: tuple[SkippedRepair, ...] = ()
    predecessors: Mapping[int, str] = {}
    while True:
        room = config.limits.repairs_per_run - len(worked)
        if room <= 0 or tally.limit_hit is not None:
            break
        queued = tuple(
            repair
            for repair in await fetch_open_repairs(pool, limit=room)
            if repair.repair_id not in worked
        )
        live_shadows = int(
            await pool.fetchval(
                "SELECT count(*) FROM repairs WHERE status = 'shadowing'"
            )
            or 0
        )
        predecessors = await _predecessor_status(pool, queued)
        ready, skipped = split_ready(
            queued,
            doors=doors,
            live_shadows=live_shadows,
            shadow_hooks=shadow_hooks,
            shadow_cap=config.limits.shadow_max_live,
            predecessor_status=predecessors,
        )
        if not ready:
            break
        tally.planned += len(ready)
        worked.update(repair.repair_id for repair in ready)
        await run_ready_queue(
            ready,
            workers=config.limits.concurrent_fixers,
            conflict_key=lease_of,
            process=work,
            should_stop=lambda: tally.limit_hit is not None,
            on_skipped=count_skipped,
        )
    # The remainder is reported from the LAST pass only. A row that stayed
    # blocked all run is one skip, not one per pass — a counter that grew
    # with the number of passes would read as a worse Saturday than it was.
    await _report_skipped(store, run_id, tally, skipped, predecessors)


async def _report_skipped(
    store: SelfhealStore,
    run_id: int,
    tally: _Tally,
    skipped: tuple[SkippedRepair, ...],
    predecessors: Mapping[int, str],
) -> None:
    """Log, count and dispose of what the run never worked."""
    tally.skipped += len(skipped)
    # One line PER REASON, never lumped: run 3 reported all twelve of its
    # skips as "unparseable probe" and two of them were something else.
    counts = Counter(s.reason for s in skipped)
    for skip in skipped:
        logger.info(
            # ONE literal event name (logging.md §8 — greppable, stable);
            # the reason is a field, never part of the name.
            "repair_skipped",
            reason=skip.reason,
            repair_id=skip.repair.repair_id,
            artifact_path=skip.repair.artifact_path,
            kind=skip.repair.kind,
        )
    if skipped:
        await store.merge_run_meta(
            run_id, {f"skipped_{reason}": n for reason, n in counts.items()}
        )
    await _park_blocked_parts(store, skipped, predecessors=predecessors)
    for skip in skipped:
        # A bot-code row re-queues itself every Saturday if merely skipped —
        # close it ONCE, marked, so the report hands it to the dev cycle
        # (owner design 2026-08-03: "помечать и убирать из очереди").
        if skip.reason == "bot_code":
            await store.merge_repair_meta(skip.repair.repair_id, {"bot_code": True})
            await store.close_repair(
                skip.repair.repair_id,
                label=CloseLabel.BECAME_TASK,
                reason=(
                    "prescription orders edits in bot code (apps/libs/webapp) — "
                    "dev-cycle work, outside the machine's estate remit"
                ),
            )


#: A predecessor in one of these has spent its attempts or been terminally
#: closed: it will not land on its own, so a part waiting on it waits forever.
#: `closed` is deliberately ABSENT — it is not one state, see `_landed_state`.
#: `decoy` is a HISTORIC status: planting was retired on 2026-08-17, and the
#: rows that carry it stay readable forever.
_TERMINAL_PREDECESSOR = frozenset({"waiting", "reverted", "decoy"})

#: A row closed with this label had its work found ALREADY IN THE TREE by the
#: already-satisfied pre-check. That is the strongest form of landed: the
#: foundation a dependent part builds on is there, it simply arrived by
#: another route. Any OTHER close label means the work is not there —
#: `became_task` moved it to other rows, `rejected` retired it.
_CLOSED_BUT_DONE = "obsolete"


async def _predecessor_status(
    pool: asyncpg.Pool, queued: tuple[QueuedRepair, ...]
) -> Mapping[int, str]:
    """Every named predecessor's state, with `closed` resolved by its LABEL.

    Run 87: part 1 of a five-part chain was closed `obsolete` by the
    already-satisfied pre-check — its scenario was already in the battery,
    quoted with file and line — and the four parts behind it PARKED, because
    the gate read the bare status `closed` as "will never land". It had
    landed, before the machine ever looked. So the label rides in the state
    this gate reads, and `closed+obsolete` counts as landed exactly like
    `fixed` does.
    """
    wanted = sorted({row.after for row in queued if row.after is not None})
    if not wanted:
        return {}
    rows = await pool.fetch(
        "SELECT id, status, close_label FROM repairs WHERE id = ANY($1::bigint[])",
        wanted,
    )
    return {int(row["id"]): _landed_state(row) for row in rows}


def _landed_state(row: asyncpg.Record) -> str:
    """The row's status, except that a DONE close reads as landed.

    Returns `fixed` for a row closed `obsolete` so both readers — the queue
    gate in `split_ready` and `_park_blocked_parts` — see one answer to one
    question: is the work this part depends on IN THE TREE?
    """
    status = str(row["status"])
    if status == "closed" and str(row["close_label"] or "") == _CLOSED_BUT_DONE:
        return "fixed"
    return status


async def _park_blocked_parts(
    store: SelfhealStore,
    skipped: tuple[SkippedRepair, ...],
    *,
    predecessors: Mapping[int, str],
) -> None:
    """Park a part whose predecessor will never land; leave the rest pending.

    Two different waits, and only one of them is over. A predecessor still
    OPEN may yet land this run or the next, so its part stays queued and says
    nothing. A predecessor that spent its attempts, was reverted, or was
    closed WITHOUT its work landing is terminal — the part would sit in the
    queue forever, re-skipped every Saturday — so it parks with the id that
    blocked it written on it. Airflow's clear-and-rerun is the way back:
    reopen the predecessor, land it, and the part re-queues.

    A predecessor closed `obsolete` is NOT terminal: `_landed_state` has
    already resolved it to `fixed`, because the pre-check found its work
    already in the tree (run 87 parked four parts on exactly that reading).

    Parked, never demoted: nobody judged this row's work, and `attempts` stays
    where it was, so it never reads on the shelf as a quality failure.
    """
    for skip in skipped:
        after = skip.repair.after
        if skip.reason != "awaiting_predecessor" or after is None:
            continue
        state = predecessors.get(after, "missing")
        if state not in _TERMINAL_PREDECESSOR and state != "missing":
            continue
        await store.merge_repair_meta(
            skip.repair.repair_id,
            {"blocked_by": after, "blocked_reason": f"predecessor is {state}"},
        )
        await store.park_repair(skip.repair.repair_id)
        logger.info(
            "repair_blocked_by_predecessor",
            repair_id=skip.repair.repair_id,
            after=after,
            predecessor_status=state,
        )


async def _process_repair(
    context: _RunContext, repair: QueuedRepair, worker_n: int
) -> None:
    """Attempt one repair up to the frozen attempt cap, then demote it."""
    spec = parse_probe(repair.probe)
    if spec is None:  # pragma: no cover — split_ready already filtered these
        return
    limits = context.config.limits
    # The verifier's LAST refusal — from a past run at first, then from this
    # run's own attempt (design ee25a8030 §4.10). The failed diff is never
    # carried with it.
    reason = repair.verdict_reason
    attempt = repair.attempts + 1
    infra_failures = 0
    while attempt <= limits.attempts_per_repair:
        if _budget_exhausted(context):
            context.tally.limit_hit = "budget"
            context.tally.skipped += 1
            logger.warning(
                "repair_skipped_budget",
                repair_id=repair.repair_id,
                spent_usd=context.tally.cost_usd,
            )
            return
        # The row carries its own last refusal into the launch — a fresh one
        # from this run replaces the stored one (design ee25a8030 §4.10).
        outcome = await _attempt_repair(
            context, replace(repair, verdict_reason=reason), spec, attempt, worker_n
        )
        if outcome.kind == "env_death":
            # The machine never got to try: the row stays exactly as it was.
            await note_env_death(
                context.store,
                context.pool,
                repair,
                run_id=context.run_id,
                tally=context.tally,
            )
            return
        # A REAL outcome — the environment is demonstrably alive again.
        context.tally.note_real_outcome()
        if outcome.kind == "done":
            return
        if outcome.kind == "infra":
            # The fixer ran; the ENGINE could not produce the evidence to
            # judge it by. Nothing about the work was learned, so the attempt
            # number does not move — but the lane carries its own cap, or a
            # broken box would re-run one row until the wall clock ends it.
            infra_failures += 1
            if infra_failures > INFRA_RETRIES_PER_REPAIR:
                logger.warning(
                    "repair_infra_retries_exhausted",
                    repair_id=repair.repair_id,
                    attempt=attempt,
                )
                # NOT demoted: shelving would record a quality failure that
                # nobody observed, and the row would read on the shelf as if
                # its own work had been judged and refused.
                return
            continue
        reason = outcome.verdict_reason or reason
        # SECOND OPINION, on the last attempt only. One worker picks its
        # approach in the first minute and the retry repeats that approach
        # more carefully — but the refusals filling the shelf are approach
        # failures, not careless ones. So the round that would otherwise end
        # in the shelf runs one more candidate, on the OTHER model, with this
        # refusal in hand. The diversity is the model, not a reworded
        # instruction: framing diversity on one model measures negligible
        # (+0.02-0.03 structural) while model diversity is ~16x larger
        # (arXiv 2607.02808), and the machine's own `hard` label was no gate
        # to route on — 8 of 568 rows ever carried it, 3 of the 4 attempted
        # went green on the ordinary path. A recorded refusal is the honest
        # hardness signal; a prediction is not.
        second = second_opinion_model(attempt)
        if (
            second is not None
            and attempt >= limits.attempts_per_repair
            and not _budget_exhausted(context)
        ):
            logger.info(
                "repair_second_opinion_started",
                repair_id=repair.repair_id,
                attempt=attempt,
                model=second,
            )
            other = await _attempt_repair(
                context,
                replace(repair, verdict_reason=reason),
                spec,
                attempt,
                worker_n,
                model_override=second,
            )
            if other.kind == "done":
                return
            reason = other.verdict_reason or reason
        attempt += 1
    await _demote(context, repair, limits.attempts_per_repair)


def _budget_exhausted(context: _RunContext) -> bool:
    return context.tally.cost_usd >= context.config.limits.run_budget_usd


_GATE_TIMEOUT_S = 900
_GATE_TAIL_CHARS = 2_000


async def run_mechanical_gates(
    cmd: tuple[str, ...], worktree: Path, *, worker_n: int
) -> tuple[str, str]:
    """Run the deterministic suite in the candidate worktree.

    Returns (status, tail): "green" | "red" (suite failures — pytest exit 1)
    | "infra" (could not produce a verdict: bad usage, timeout, no tests).
    `PG_TEST_NS` namespaces the per-worker test databases so a gate run can
    never clobber a suite running elsewhere (`tests/conftest.py`).
    """
    env = os.environ | {"PG_TEST_NS": f"selfheal-gate-w{worker_n}"}
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=worktree,
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), _GATE_TIMEOUT_S)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        return "infra", f"gate suite timed out after {_GATE_TIMEOUT_S}s"
    tail = out.decode(errors="replace")[-_GATE_TAIL_CHARS:]
    if proc.returncode == 0:
        return "green", ""
    if proc.returncode == 1:
        return "red", tail
    return "infra", tail


async def _gates_outcome(
    context: _RunContext, repair: QueuedRepair, attempt: int, worktree: Path
) -> AttemptOutcome | None:
    """None = green, proceed to the verifier; an outcome ends the round.

    One re-run filters a transient red (the SWE-bench cross-check spirit);
    a second red is real. The refusal carries the gate's own tail — the
    exact violated constraint is what lets attempt 2 converge (the Aider /
    AutoCodeRover feedback shape), where run 96's judge-only round shipped
    two cap-breaking edits blind.
    """
    cmd = context.config.gates_cmd
    if cmd is None:
        return None
    status, tail = await run_mechanical_gates(cmd, worktree, worker_n=attempt)
    if status == "red":
        status, tail = await run_mechanical_gates(cmd, worktree, worker_n=attempt)
        if status == "green":
            logger.warning("repair_gate_flake_absorbed", repair_id=repair.repair_id)
    if status == "green":
        return None
    if status == "red":
        logger.warning(
            "repair_gates_red",
            repair_id=repair.repair_id,
            attempt=attempt,
        )
        refusal = (
            f"mechanical gates red in the candidate worktree ({' '.join(cmd)}): {tail}"
        )
        # Same persistence contract as the verifier (1662) and the battery
        # (hook_repair): the refusal reaches the ROW, not just this run's
        # in-memory attempt loop.
        await context.store.merge_repair_meta(
            repair.repair_id, {"verdict_reason": refusal}
        )
        return AttemptOutcome(kind="failed", verdict_reason=refusal)
    logger.warning("repair_gates_infra", repair_id=repair.repair_id, detail=tail[:200])
    return AttemptOutcome(kind="infra")


async def _attempt_repair(
    context: _RunContext,
    repair: QueuedRepair,
    spec: ProbeSpec,
    attempt: int,
    worker_n: int,
    model_override: str | None = None,
) -> AttemptOutcome:
    """One fixer+verifier round — done, failed, an env death, or infra.

    `model_override` is the SECOND OPINION candidate: the same work order, the
    same judge, a different model. Everything else about the round is
    identical, so the two candidates differ only where the evidence says
    diversity actually comes from.
    """
    config = context.config
    branch = branch_for_fixer(context.run_id, worker_n)
    grants = _grants_for(context, repair)
    worktree = await asyncio.to_thread(
        create_fixer_worktree,
        config.repo_root,
        run_id=context.run_id,
        worker_n=worker_n,
        artifact_path=repair.artifact_path or "",
        extra_roots=grants,
        probe_tier=spec.tier,
    )
    try:
        # Fail-to-pass pre-start (run 15): a fact probe that is ALREADY green
        # on the unfixed tree cannot measure any fix (inverted, comment-bound,
        # or satisfied by a survived side effect — 5 of 20 queue probes on
        # 2026-08-03). Park for re-equip WITHOUT burning attempts.
        if attempt == 1 and spec.tier == "fact":
            _, already_green = await _rerun_probe(spec, worktree)
            if already_green:
                logger.warning(
                    "repair_probe_vacuous",
                    repair_id=repair.repair_id,
                    probe=spec.body[:200],
                )
                await context.store.record_attempt_result(
                    repair.repair_id,
                    AttemptResult(
                        attempts=repair.attempts,
                        status="waiting",
                        run_id=context.run_id,
                        tokens=0,
                        cost_usd=0.0,
                        verdict="red",
                    ),
                )
                await context.store.merge_repair_meta(
                    repair.repair_id, {"probe_vacuous": True}
                )
                context.tally.skipped += 1
                return AttemptOutcome(kind="done")
        # The TEXT tier's twin of that pre-start, and the same principle: do
        # not pay a fixer to discover there is nothing to do.
        if (
            attempt == 1
            and spec.tier != "fact"
            and await _already_satisfied(context, repair, worktree)
        ):
            context.tally.skipped += 1
            return AttemptOutcome(kind="done")
        logger.info(
            "repair_attempt_started",
            repair_id=repair.repair_id,
            attempt=attempt,
            hard=repair.hard,
        )
        budget_left = max(0.0, config.limits.run_budget_usd - context.tally.cost_usd)
        # One fact sheet, stat-ed on the pre-fix tree, read by fixer AND
        # verifier (run 19: a ghost filename burned two attempts, and a true
        # citation of an existing guard was rejected as unsubstantiated).
        paths_note = paths_report(repair.action, worktree)
        fixer = await run_claude(
            build_fixer_launch(
                repair,
                lane=FixerLane(
                    attempt=attempt, worker_n=worker_n, model=model_override
                ),
                run_id=context.run_id,
                worktree=worktree,
                limits=config.limits,
                budget_left_usd=budget_left,
                facts=PrescriptionFacts(
                    paths_note=paths_note,
                    extra_roots=grants,
                    shadow_lane=await shadow_lane_repair(context, repair),
                ),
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
        if is_env_death(fixer):
            # Nothing was tried: no tokens burned, no session to judge.
            logger.warning(
                "repair_fixer_env_death",
                repair_id=repair.repair_id,
                error=fixer.error,
            )
            return AttemptOutcome(kind="env_death")
        if not fixer.ok:
            logger.warning(
                "repair_fixer_failed", repair_id=repair.repair_id, error=fixer.error
            )
            return AttemptOutcome(kind="failed")
        shas = await asyncio.to_thread(commits_ahead, config.repo_root, branch)
        if not shas:
            logger.warning("repair_fixer_made_no_commit", repair_id=repair.repair_id)
            return AttemptOutcome(kind="failed")
        # The refusal TEXT, not just the boolean: it is what attempt 2 of this
        # same run is shown (run 78, repair 791 — a battery red that named its
        # failing scenario reached the row and nothing else, so the retry was
        # blind to a refusal that had already spelled the answer out).
        refusal = await battery_refusal(context, repair, attempt, worktree)
        if refusal is not None:
            return AttemptOutcome(kind="failed", verdict_reason=refusal)
        gates = await _gates_outcome(context, repair, attempt, worktree)
        if gates is not None:
            return gates
        return await _verify_and_land(
            context,
            repair,
            attempt,
            worktree,
            branch,
            shas,
            fixer=fixer,
            paths_note=paths_note,
        )
    finally:
        await asyncio.to_thread(
            remove_fixer_worktree, config.repo_root, worktree, branch
        )


def _attempt_spend(*calls: ClaudeOutcome | None) -> tuple[int, float]:
    """Tokens and dollars of ONE attempt — every model call it actually paid.

    Run 81 measured the cost of getting this wrong: the run's repair rows
    summed to $0.47 while its own log showed $50.47 across 19 calls, because
    only the verifier's fee ever reached a row. The run TALLY was always
    honest (both halves are charged to it), so the budget never drifted — but
    every per-repair question was asked of the judge's fee alone.
    """
    return (
        sum(call.tokens for call in calls if call is not None),
        sum(call.cost_usd for call in calls if call is not None),
    )


async def _already_satisfied(
    context: _RunContext, repair: QueuedRepair, worktree: Path
) -> bool:
    """True when the order's work is already in the tree — then close it.

    A row can sit in the queue for weeks, and the defect may be fixed by hand
    or by another repair meanwhile. The fixer then correctly changes nothing,
    which the machine records as `repair_fixer_made_no_commit`, spends both
    attempts on and shelves as a failure. History says how often: 26 of 75
    rejected rows were eventually closed BY HAND as "already fixed" / "not a
    defect" / "superseded" / "no target left", plus three refused with the bare
    reason "the fixer changed nothing in the skill".

    The bar for closing is the same a human close needs — quoted lines from
    the current tree — because the opposite error is worse and documented:
    Kubernetes' own maintainers filed complaints that their stale-close bot
    retired LIVE issues, including priority/critical-urgent ones, by judging
    inactivity instead of the defect. Anything short of a quoted yes falls
    through to the ordinary fixer, and a dead subprocess never closes a row.
    """
    if not repair.action:
        return False
    outcome = await run_claude(
        build_already_satisfied_launch(
            prescription=repair.action,
            red_evidence=repair.red_evidence,
            paths_note=paths_report(repair.action, worktree),
            cwd=worktree,
            limits=context.config.limits,
        ),
        claude_bin=context.config.claude_bin,
    )
    context.tally.charge(cost_usd=outcome.cost_usd, tokens=outcome.tokens)
    if not outcome.ok:
        # UNKNOWN, NOT NO. The check did not answer — it died, timed out or
        # hit its turn cap — and the machine proceeds to the fixer, which is
        # the safe default. But it must SAY SO: run 90 spent $0.46 here, read
        # the silence as "not satisfied", and paid three more fixers to
        # discover the work was already done. Kubernetes keeps `Unknown`
        # separate from `False` for exactly this reason — a controller must
        # be able to tell "we know it is not" from "we never saw".
        logger.warning(
            "repair_precheck_unknown",
            repair_id=repair.repair_id,
            reason=outcome.result_text[:200] or "no result text",
        )
        return False
    evidence = parse_satisfied(outcome.result_text)
    if evidence is None:
        return False
    await context.store.merge_repair_meta(
        repair.repair_id, {"already_satisfied": evidence[:_SATISFIED_EVIDENCE_BYTES]}
    )
    await context.store.close_repair(
        repair.repair_id,
        label=CloseLabel.OBSOLETE,
        reason=(
            f"already satisfied on the tree before any fixer ran: "
            f"{evidence[:_SATISFIED_EVIDENCE_BYTES]}"
        ),
    )
    logger.info("repair_already_satisfied", repair_id=repair.repair_id)
    return True


async def _refuse_out_of_lease(
    context: _RunContext,
    repair: QueuedRepair,
    attempt: int,
    branch: str,
    fixer: ClaudeOutcome,
) -> AttemptOutcome | None:
    """THE CHEAP GATE FIRST (run 79) — None when the diff stayed in its lease.

    A fixer diff that deleted a sibling repair's freshly-landed bundle,
    stripped a function from a shared lib its prescription never named and
    removed another row's battery scenarios reached the VERIFIER, which
    refused it — by the luck of a careful judge. `validate_diff_scope` already
    knew; it just ran at landing, behind the paid, fallible judgement.
    Deterministic, free, and first: an out-of-lease path fails the attempt
    with a named refusal and no model is consulted at all. The verifier stays
    the last line, never the only one.
    """
    outside = await asyncio.to_thread(
        validate_diff_scope,
        context.config.repo_root,
        branch,
        repair.artifact_path or "",
        _grants_for(context, repair),
    )
    if not outside:
        return None
    refusal = (
        "The diff touches paths OUTSIDE this repair's lease: "
        f"{', '.join(outside)}. A repair writes its declared artifact, its "
        "granted roots and tests/** — nothing else, and it never removes "
        "another repair's work. Redo the change inside the lease."
    )
    logger.warning(
        "repair_diff_out_of_lease",
        repair_id=repair.repair_id,
        outside=list(outside),
    )
    tokens, cost_usd = _attempt_spend(fixer)
    await context.store.record_attempt_result(
        repair.repair_id,
        AttemptResult(
            attempts=attempt,
            status="open",
            run_id=context.run_id,
            tokens=tokens,
            cost_usd=cost_usd,
            verdict="red",
        ),
    )
    await context.store.merge_repair_meta(repair.repair_id, {"verdict_reason": refusal})
    return AttemptOutcome(kind="failed", verdict_reason=refusal)


async def _verify_and_land(
    context: _RunContext,
    repair: QueuedRepair,
    attempt: int,
    worktree: Path,
    branch: str,
    shas: tuple[str, ...],
    *,
    fixer: ClaudeOutcome,
    paths_note: str | None = None,
) -> AttemptOutcome:
    # The fixer's own text IS the action summary — one source, so the row can
    # never describe work by a report the attempt did not produce.
    action = fixer.result_text
    config = context.config
    spec = parse_probe(repair.probe)
    assert spec is not None  # split_ready admitted only parseable probes
    # THE CHEAP GATE FIRST (run 79): a fixer diff that deleted a sibling
    # repair's freshly-landed bundle, stripped a function from a shared lib
    # its prescription never named and removed another row's battery
    # scenarios reached the VERIFIER, which refused it — by the luck of a
    # careful judge. `validate_diff_scope` already knew; it just ran at
    # landing, behind the paid, fallible judgement. Deterministic, free, and
    # first: an out-of-lease path fails the attempt with a named refusal and
    # no model is consulted at all. The verifier stays the last line, never
    # the only one.
    out_of_lease = await _refuse_out_of_lease(context, repair, attempt, branch, fixer)
    if out_of_lease is not None:
        return out_of_lease
    rerun_output, fact_green = await _rerun_probe(spec, worktree)
    # BOTH tiers (run 77): the fact tier used to send the rerun transcript
    # alone, and every shadow-lane hook verdict died on it — a green check
    # proves the check passed, never that the prescription was implemented.
    # The diff is the evidence; the transcript is its companion.
    diff = await _branch_diff(config.repo_root, branch)
    if diff is None:
        # No evidence, so no judgement: an empty diff would read as an honest
        # no-op fix and cost the row an attempt it never had a chance at.
        logger.warning("repair_diff_uncomputable", repair_id=repair.repair_id)
        return AttemptOutcome(kind="infra")

    verdict, verdict_reason, verifier = await _ask_verifier(
        context, spec, rerun_output, diff, repair, paths_note=paths_note
    )
    context.tally.charge(cost_usd=verifier.cost_usd, tokens=verifier.tokens)
    if is_env_death(verifier):
        # Checked BEFORE the red branch: `_ask_verifier` hands `parse_verdict`
        # an empty string when the process died, and that reads as an honest
        # red. It is not one — nobody judged anything (design ee25a8030
        # §4.3, plan 23371372b C12).
        logger.warning("repair_verifier_env_death", repair_id=repair.repair_id)
        return AttemptOutcome(kind="env_death")
    green = verdict == "green" and (spec.tier != "fact" or fact_green)
    if not green:
        # PROVENANCE FROM THE INPUT, never from the verdict's wording.
        #
        # A refusal about the WORK and a refusal about the WORLD are two
        # different facts, and the verdict's prose cannot tell them apart:
        # run 89's verifier wrote "red" while reasoning entirely from a
        # failing probe ("the diff text matches the prescription exactly ...
        # but the registered probe rerun returned exit=1").
        #
        # So the cause is computed from what the decision was MADE ON: if the
        # evidence bundle carried a failing probe, the refusal is about the
        # WORLD, whatever the verifier wrote. This is the Kubernetes
        # reason/message split and GitHub's state/description split: the
        # machine-readable cause is stamped by the component that owns the
        # fact, never inferred from prose written by another.
        probe_failed = spec.tier == "fact" and not fact_green
        cause: RedCause = "probe" if probe_failed else "verdict"
        return await _record_red(
            context,
            repair,
            attempt,
            verifier,
            action,
            Refusal(
                reason=verdict_reason,
                diff=diff,
                cause=cause,
                probe_transcript=rerun_output or "",
            ),
            fixer,
        )

    shadow_lane = await shadow_lane_repair(context, repair)
    if shadow_lane and await _shadow_diff_is_out_of_lane(
        config.repo_root, repair, branch
    ):
        return await _record_red(
            context,
            repair,
            attempt,
            verifier,
            action,
            Refusal(
                reason=(
                    "the diff edits the LIVE hook; a shadow-lane repair writes "
                    "the candidate BUNDLE only"
                )
            ),
            fixer,
        )
    return await _land_and_record(
        context,
        repair,
        attempt,
        spec,
        shas,
        shadow_lane=shadow_lane,
        verifier=verifier,
        fixer=fixer,
    )


async def _land_and_record(
    context: _RunContext,
    repair: QueuedRepair,
    attempt: int,
    spec: ProbeSpec,
    shas: tuple[str, ...],
    *,
    shadow_lane: bool,
    verifier: ClaudeOutcome,
    fixer: ClaudeOutcome,
) -> AttemptOutcome:
    """Merge the accepted work and stamp the row — the half after judgement.

    Split out of `_verify_and_land` so each half stays readable: everything
    above decides WHETHER the work is accepted, everything here decides what
    the tree and the row look like once it is.
    """
    action = fixer.result_text
    commit_sha = await _land_repair(context, repair, shas)
    if commit_sha is None:
        logger.warning("repair_merge_refused", repair_id=repair.repair_id)
        return AttemptOutcome(kind="failed")
    # The post-merge belt: what LANDED is what the next session executes, so a
    # hook is re-judged against the INSTALLED set. A red reverts it and the
    # attempt is not a fix.
    settled = (
        await settle_landed_hook(context, repair, commit_sha)
        if commit_sha is not None
        else "stood"
    )
    tokens, cost_usd = _attempt_spend(fixer, verifier)
    if settled != "stood":
        await context.store.record_attempt_result(
            repair.repair_id,
            AttemptResult(
                attempts=attempt,
                # A FAILED revert must not read as `reverted` — the broken
                # commit is still live; the row parks as `waiting` and the
                # escalation row settle opened carries the urgent work.
                status="reverted" if settled == "reverted" else "waiting",
                run_id=context.run_id,
                tokens=tokens,
                cost_usd=cost_usd,
                verdict="red",
                verifier_model=VERIFIER_MODEL,
            ),
        )
        # TERMINAL for this run, so `done`: retrying would land the same diff
        # and revert it again. The tally's `done` is deliberately NOT
        # incremented — the row reads `reverted` with its reason.
        return AttemptOutcome(kind="done")
    parked = await _stamp_shadow_install_or_park(
        context, repair, attempt, shadow_lane, commit_sha, verifier, fixer
    )
    if parked is not None:
        return parked
    await context.store.record_attempt_result(
        repair.repair_id,
        AttemptResult(
            attempts=attempt,
            status="shadowing" if shadow_lane else "fixed",
            run_id=context.run_id,
            tokens=tokens,
            cost_usd=cost_usd,
            verdict="green",
            verifier_model=VERIFIER_MODEL,
            green_tier=spec.tier,
            commit_sha=commit_sha,
            result_summary=action,
            provisional_until_uses=(
                _PROVISIONAL_USES if spec.tier == "model_opinion" else None
            ),
        ),
    )
    if shadow_lane:
        await context.store.merge_repair_meta(
            repair.repair_id,
            {
                "shadow": {
                    "stage": "shadow",
                    "installed_at": datetime.now(UTC).isoformat(),
                }
            },
        )
    context.tally.done += 1
    logger.info(
        "repair_verdict_green",
        repair_id=repair.repair_id,
        attempt=attempt,
        green_tier=spec.tier,
        commit_sha=commit_sha,
    )
    return AttemptOutcome(kind="done")


#: How much of a red-judged diff the row keeps as evidence. Enough to read
#: back WHAT was refused, far short of archiving the tree.
RED_DIFF_KEPT_BYTES = 20_000

#: Why an attempt was refused. `verdict` = the judge read the work and said
#: no — a statement about the WORK. `probe` = the judge was content but a
#: mechanical check was not — a statement about the WORLD, which a later
#: repair can legitimately falsify. Diagnostic only since the judge canary was
#: retired (2026-08-17); the two are never the same failure and a row that
#: cannot tell them apart cannot be read back honestly.
RedCause = Literal["verdict", "probe"]


@dataclass(frozen=True, slots=True)
class Refusal:
    """One refusal, whole: its words, its evidence and WHY it happened.

    They travel together because they are read together — the reason feeds the
    next attempt, and the diff, the cause and the probe transcript are what a
    human reads back when asking why a row never landed. A refusal recorded
    without its cause cannot be told apart from a failing check afterwards,
    and runs 83, 89 and 90 each cost a closed door to that confusion.
    """

    reason: str
    diff: str = ""
    cause: RedCause = "verdict"
    probe_transcript: str = ""


async def _record_red(
    context: _RunContext,
    repair: QueuedRepair,
    attempt: int,
    verifier: ClaudeOutcome,
    action: str,
    refusal: Refusal,
    fixer: ClaudeOutcome | None = None,
) -> AttemptOutcome:
    """Book one refused attempt, keeping WHY on the row (extracted from
    design ee25a8030 §4.3).

    `result_summary` is the FIXER's own text and was actively misleading on a
    red, so the verifier's reason rides in meta — and from design ee25a8030
    §4.10 it is also what attempt 2 is shown.

    A red is the attempt whose price most needs to be honest: refusals are
    where the money goes, and run 81's shelved rows each recorded $0.00 while
    repair 946 alone burned 74 turns and $6.78 on its first round.
    """
    tokens, cost_usd = _attempt_spend(fixer, verifier)
    await context.store.record_attempt_result(
        repair.repair_id,
        AttemptResult(
            attempts=attempt,
            status="open",
            run_id=context.run_id,
            tokens=tokens,
            cost_usd=cost_usd,
            verdict="red",
            verifier_model=VERIFIER_MODEL,
            result_summary=action,
        ),
    )
    meta: dict[str, object] = {}
    verdict_reason, diff = refusal.reason, refusal.diff
    if verdict_reason:
        meta["verdict_reason"] = verdict_reason
    if diff:
        # THE REFUSAL, WHOLE. What was proposed, what was ordered, why it
        # was refused and what the mechanical check said — the four together
        # are what makes a red row readable months later. Kept as evidence,
        # never as an input the machine acts on by itself.
        meta["red_diff"] = diff[:RED_DIFF_KEPT_BYTES]
        meta["red_prescription"] = action[:RED_DIFF_KEPT_BYTES]
        meta["red_cause"] = refusal.cause
        if refusal.probe_transcript:
            meta["red_probe_transcript"] = refusal.probe_transcript[
                :RED_DIFF_KEPT_BYTES
            ]
    if meta:
        await context.store.merge_repair_meta(repair.repair_id, meta)
    logger.info(
        "repair_verdict_red",
        repair_id=repair.repair_id,
        attempt=attempt,
        reason=verdict_reason,
    )
    return AttemptOutcome(kind="failed", verdict_reason=verdict_reason or None)


def _read_shadow_manifest(repo_root: Path) -> Mapping[str, BatteryEntry]:
    """The battery manifest, or an EMPTY map when it cannot be read.

    Degrade, never kill (the `sweep_all_batteries` precedent): with no
    manifest no hook is on the shadow lane, which is exactly the pre-ladder
    behaviour, and the repairs this run could still do are not lost with it.
    """
    try:
        return load_manifest(repo_root)
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        logger.warning("shadow_manifest_unreadable", error=str(exc))
        return {}


def _grants_for(context: _RunContext, repair: QueuedRepair) -> tuple[str, ...]:
    """The prescription grants for one repair — pure, recomputed per use.

    The shadow lane's two roots ride HERE, not at any one call site, so the
    ready-queue lease, the worktree grants, the prompt's paths line and
    `validate_diff_scope` all widen together — the `grant_roots` law.

    EVERY hook repair leases the battery the manifest pairs it with, shadow
    lane or not. The manifest is precisely the map from a hook to its judge,
    while `shadow` says something else entirely — whether the repair ships a
    candidate bundle instead of editing the live file. Tying the battery key
    to the shadow flag made an order that touches both hook and battery
    unfixable for every shadow:false hook: run 81 and run 83 each refused
    repair 974 for writing `battery-checkout-claim.sh`, while its own
    prescription called that battery «inside this row's lease as the hook's
    own battery». The work order and the lease disagreed about one file.
    """
    grants = grant_roots(
        repair.action,
        declared_path=repair.artifact_path or "",
        registry=context.registry,
        doors=context.doors,
    )
    if repair.kind != "hook" or repair.artifact_path is None:
        return grants
    entry = context.shadow_manifest.get(repair.artifact_path)
    if entry is None:
        return grants
    if entry.shadow:
        return grants + shadow_lease_roots(repair.artifact_path, entry.battery)
    return grants + battery_lease_root(entry.battery)


async def _stamp_shadow_install_or_park(
    context: _RunContext,
    repair: QueuedRepair,
    attempt: int,
    shadow_lane: bool,
    commit_sha: str | None,
    verifier: ClaudeOutcome,
    fixer: ClaudeOutcome,
) -> AttemptOutcome | None:
    """Stamp a landed candidate's install; None means carry on to `shadowing`.

    The candidate is INSTALLED, not enforced: the attempt succeeded, the
    repair has not. `shadowing` is that honest in-between (§4.9), and the
    three conductor-owned stamps go in now so the rung's clock starts.
    A bundle whose shadow.json cannot be stamped can never ride — the rung
    clocks never start and the settle leg skips it forever, so an unstamped
    `shadowing` row would be invisible until someone tripped over the bundle.
    That case parks the row `waiting` with the reason on it, so the queue
    re-equips it instead, and returns the terminal outcome.
    """
    if not shadow_lane or commit_sha is None:
        return None
    if await stamp_shadow_install(context, repair, commit_sha):
        context.tally.shadowed += 1
        return None
    tokens, cost_usd = _attempt_spend(fixer, verifier)
    await context.store.record_attempt_result(
        repair.repair_id,
        AttemptResult(
            attempts=attempt,
            status="waiting",
            run_id=context.run_id,
            tokens=tokens,
            cost_usd=cost_usd,
        ),
    )
    await context.store.merge_repair_meta(
        repair.repair_id, {"shadow": {"park_reason": "stamp_failed"}}
    )
    return AttemptOutcome(kind="done")


async def _land_repair(
    context: _RunContext, repair: QueuedRepair, shas: tuple[str, ...]
) -> str | None:
    """Merge a GREEN repair into the tree."""
    grants = _grants_for(context, repair)
    trial_root = context.tally.trial_root
    async with context.merge_lock:  # merge-one-at-a-time (M2)
        if trial_root is not None:
            # TRIAL run: the fixer's commits live in the main checkout, so the
            # scope check reads from there while the pick happens in the trial
            # worktree. Master is not touched at all.
            return await asyncio.to_thread(
                cherry_pick_into,
                trial_root,
                shas,
                repair.artifact_path or "",
                source_root=context.config.repo_root,
                extra_roots=grants,
            )
        return await asyncio.to_thread(
            cherry_pick_into_master,
            context.config.repo_root,
            shas,
            repair.artifact_path or "",
            extra_roots=grants,
        )


async def _rerun_probe(spec: ProbeSpec, worktree: Path) -> tuple[str | None, bool]:
    """FACT tier: the CONDUCTOR reruns the probe — never the fixer (C3).

    A two-line delegate: the body lives in `home_estate.rerun_probe` so both
    lanes share ONE subprocess contract instead of two copies that drift.
    """
    return await rerun_probe(spec, worktree, timeout_s=_PROBE_RERUN_TIMEOUT_S)


async def _shadow_diff_is_out_of_lane(
    repo_root: Path, repair: QueuedRepair, branch: str
) -> bool:
    """Invariant I5, checked BEFORE anything merges.

    On the shadow lane the live hook is written only by the conductor's own
    enforce swap, weeks later, so a fixer diff that touches it is refused
    mechanically — no prompt wording is relied on. A git failure refuses too
    (fail-closed): an unreadable diff must never read as a clean one.
    """
    changed = await _branch_paths(repo_root, branch)
    if changed is None:
        return True
    return bool(refuse_live_hook_edit(changed, hook_path=repair.artifact_path or ""))


async def _branch_paths(repo_root: Path, branch: str) -> tuple[str, ...] | None:
    """Every repo-relative path the branch touches; None when git could not say.

    The distinction is the whole point: a FAILED `diff --name-only` yields an
    empty list, which reads exactly like "this diff touches nothing forbidden"
    and would wave a live-hook edit straight through. The caller refuses on
    None (fail-closed, the repair-31 law this estate already follows).
    """
    result = await asyncio.to_thread(
        subprocess.run,
        [*_DIFF_FROM_BASE(repo_root, branch), "--name-only"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        logger.warning(
            "branch_paths_failed",
            branch=branch,
            returncode=result.returncode,
            stderr=result.stderr[:500],
        )
        return None
    return tuple(line for line in result.stdout.splitlines() if line)


def _DIFF_FROM_BASE(repo_root: Path, branch: str) -> list[str]:
    """The branch's OWN work — from where it forked, not from master's tip.

    `git diff master..branch` is documented as synonymous with `git diff
    master branch`: a tip-to-tip comparison with no merge base in it. Four
    fixers run at once here, so master moves while a branch is being worked,
    and everything master gained since the fork reads in that form as a
    DELETION by the branch. Run 81, repair 1001: the verifier refused a
    correct hook for "deletes the unrelated candidate bundle" and "modifies
    the battery" — both were a sibling's additions, and `validate_diff_scope`,
    which already asked from the merge base, reported nothing out of scope in
    the very same attempt.

    `--merge-base` is git's own spelling of `master...branch` (git-diff(1):
    "git diff --merge-base A B is equivalent to git diff $(git merge-base A B)
    B"), since git 2.30. Do NOT port `git log`'s three-dot meaning here — for
    `log` it is the SYMMETRIC difference of two commit sets; for `diff` it
    just moves the "before" side to the fork point.
    """
    return ["git", "-C", str(repo_root), "diff", "--merge-base", "master", branch]


async def _branch_diff(repo_root: Path, branch: str) -> str | None:
    """The branch's own diff, or None when git could not compute one.

    None is NOT an empty diff. The merge-base form dies `fatal: no merge base
    found` (exit 128) where the tip-to-tip form silently succeeded — unrelated
    histories, a rewritten base, a shallow clone that cannot reach the fork —
    and an empty string reads to the verifier exactly like a fixer that
    changed nothing (repair 1003's refusal: "No diff was captured, so there is
    no evidence of any change at all"). The caller must treat None as an
    INFRASTRUCTURE failure and judge nothing.
    """
    result = await asyncio.to_thread(
        subprocess.run,
        _DIFF_FROM_BASE(repo_root, branch),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        logger.warning(
            "branch_diff_failed",
            branch=branch,
            returncode=result.returncode,
            stderr=result.stderr[:500],
        )
        return None
    return result.stdout


async def _ask_verifier(
    context: _RunContext,
    spec: ProbeSpec,
    rerun_output: str | None,
    diff: str,
    repair: QueuedRepair,
    *,
    paths_note: str | None = None,
) -> tuple[Verdict, str, ClaudeOutcome]:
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
                prescription=repair.action,
                facts=PrescriptionFacts(
                    paths_note=paths_note,
                    shadow_lane=await shadow_lane_repair(context, repair),
                ),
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
    # Lives in launchers.py, which also owns VERDICT_SCHEMA — the shape and
    # its reader are one fact, and both lanes (repo, home) share one copy.
    verdict, reason, unmet = parse_verdict(outcome.result_text if outcome.ok else "")
    if unmet:
        # The salvage record: the judge named exactly what is missing, so the
        # gap can become its own row instead of the whole attempt (and the
        # part that WAS done) being paid for again — run 78-80's repair 974
        # died with «the resolver change is correct» inside its own refusal.
        await context.store.merge_repair_meta(
            repair.repair_id, {"unmet_parts": list(unmet)}
        )
    return verdict, reason, outcome


async def _demote(context: _RunContext, repair: QueuedRepair, attempts: int) -> None:
    """Two failures = forced demotion back to the queue (D21).

    Unless the verifier said which parts were met: then the REMAINDER is
    re-queued and the row retires as work that became other work, so the next
    run pays for what is left instead of for the whole order again.
    """
    if await _salvage_unmet_parts(context, repair):
        return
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


async def _move_dependents(
    context: _RunContext, parent_id: int, *, onto: int | None
) -> None:
    """Re-point every row waiting on `parent_id` at the LAST salvaged part.

    A parent that is salvaged closes `became_task` — "the work is not in the
    tree, it moved to other rows" — and the queue gate reads that as a
    predecessor that will never land. Anything chained behind it then parks
    with `awaiting_predecessor` on every run for ever: run 90 left repairs
    1065 and 1149 in exactly that state, and nothing in the machine could
    have freed them. So the chain is repaired at the moment it is broken.
    The LAST part, not the first: the dependent was written to build on the
    parent's whole order, and the parts are worked in the order they were
    named, so the whole order exists only once the last one lands.
    """
    if onto is None:  # pragma: no cover — a written salvage always has a part
        return
    moved = await context.pool.fetch(
        "UPDATE repairs SET meta = meta || jsonb_build_object('after', $2::bigint), "
        "updated_at = now() "
        "WHERE (meta ->> 'after')::bigint = $1 AND status IN ('open', 'waiting') "
        "RETURNING id",
        parent_id,
        onto,
    )
    if moved:
        logger.info(
            "repair_dependents_moved",
            parent_id=parent_id,
            onto=onto,
            moved=[row["id"] for row in moved],
        )


async def _salvage_unmet_parts(context: _RunContext, repair: QueuedRepair) -> bool:
    """Re-queue only what the verifier said was MISSING; True when it did.

    The verifier has answered part by part since run 81 — repair 1001's
    refusal confirmed the core behaviour change was correctly implemented and
    listed four separate unmet points — and until now nothing read that list:
    both writers stored it, no reader existed, and a demotion threw the
    confirmed half away with the rest.

    One child per unmet part, chained in order through the same field the
    split verb uses, so the remainder is worked in the order the verifier
    named it. The parent closes `became_task`, exactly as a split parent does.
    A row with no recorded parts (an older red, or a wholesale refusal) is not
    salvageable and falls through to the ordinary demotion.
    """
    row = await context.pool.fetchrow(
        "SELECT meta -> 'unmet_parts' AS parts FROM repairs WHERE id = $1",
        repair.repair_id,
    )
    raw = (row or {}).get("parts")
    parts = [
        part.strip()
        for part in (raw if isinstance(raw, list) else [])
        if isinstance(part, str) and part.strip()
    ]
    if not parts or repair.artifact_path is None or repair.probe is None:
        return False
    written = 0
    previous: int | None = None
    for index, part in enumerate(parts):
        meta: dict[str, object] = {
            "run_id": context.run_id,
            "salvage_from": repair.repair_id,
            "part": index + 1,
            # THE DEAD-LETTER COUNTER (SQS `maxReceiveCount`). Rework is
            # bounded, and the bound is only enforceable if each generation
            # knows which one it is. Run 92 worked one order six generations
            # deep in a single afternoon because nothing counted.
            "salvage_depth": repair.salvage_depth + 1,
        }
        # WHAT TRAVELS IS WHAT WAS OBSERVED. The child's whole order is the
        # part the verifier listed as unmet — never the prose it reasoned in.
        # Run 92's first refusal guessed "the AST stage is satisfied ... so
        # the pytest stage is what fails"; the guess was wrong, and from the
        # second generation it read as settled fact. Measured: 6 of 6
        # generations carrying the guess chased it, 3 of 3 workers given the
        # same order without it found the real obstacle themselves. The
        # reasoning stays on the PARENT row (`meta.verdict_reason`), readable
        # by a human, and is never a child's premise.
        if previous is not None:
            meta["after"] = previous
        inserted = await context.store.insert_repair_seed(
            RepairSeed(
                seed_key=f"salvage-{repair.repair_id}-{index}",
                found_by=FoundBy.SELF_REVIEW,
                repair_class="retro_split",
                red_evidence=(
                    f"Part {index + 1} of {len(parts)} left unmet by repair "
                    f"{repair.repair_id}, whose other parts the verifier "
                    f"confirmed. The rest of that order is already done."
                ),
                status=RepairStatus.OPEN,
                artifact_path=repair.artifact_path,
                probe=repair.probe,
                action=part,
                meta=meta,
            )
        )
        if inserted is not None:
            written += 1
            previous = inserted
    if written == 0:
        # Every child already existed (a re-run of the same salvage): nothing
        # was queued, so the parent must NOT retire — it would vanish.
        return False
    await _move_dependents(context, repair.repair_id, onto=previous)
    await context.store.close_repair(
        repair.repair_id,
        label=CloseLabel.BECAME_TASK,
        reason=(
            f"attempts exhausted; the verifier confirmed the rest, so the "
            f"{written} unmet part(s) were re-queued as their own rows "
            f"(run {context.run_id})"
        ),
    )
    logger.info(
        "repair_salvaged",
        repair_id=repair.repair_id,
        parts=written,
    )
    return True


async def _main() -> None:
    parser = argparse.ArgumentParser(description="selfheal Saturday conductor")
    parser.add_argument(
        "--run-type", choices=("saturday", "manual"), default="saturday"
    )
    parser.add_argument("--skip-works", action="store_true")
    parser.add_argument(
        "--works",
        choices=("all", "retro"),
        default="all",
        help="which Saturday works run: 'retro' re-equips parked rows without "
        "paying for mock-sync + checkup (ignored with --skip-works)",
    )
    args = parser.parse_args()
    setup_logging(json_logs=False)
    legs = ("retro",) if args.works == "retro" else ("retro", "mock_sync", "checkup")
    summary = await run_conductor(
        ConductorConfig(
            run_type=args.run_type,
            triggered_by="timer" if args.run_type == "saturday" else "owner",
            skip_works=args.skip_works,
            works_legs=legs,
        )
    )
    print(
        f"run {summary.run_id}: {summary.status} — planned {summary.planned}, "
        f"done {summary.done}, skipped {summary.skipped}, "
        f"doors={summary.doors}, cost=${summary.cost_usd:.2f} "
        f"(works ${summary.works_cost_usd:.2f})"
    )
    if summary.deferred_reason is not None:
        # The operator is at the keyboard on a manual run — the reason the
        # machine did nothing must be on his screen, not only in the DB.
        print(f"  deferred: {summary.deferred_reason} — {summary.deferred_detail}")


if __name__ == "__main__":
    asyncio.run(_main())
