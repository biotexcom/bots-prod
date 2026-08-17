"""Conductor end-to-end on the stub binary + a throwaway DB — zero tokens."""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Awaitable, Callable
from dataclasses import replace
from pathlib import Path

import asyncpg
import pytest
import structlog

from tests.tooling.selfheal.conftest import run_git
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine import conductor as conductor_mod
from tooling.selfheal.engine import home_estate as home_estate_mod
from tooling.selfheal.engine import launchers as launchers_mod
from tooling.selfheal.engine import preflight as preflight_mod
from tooling.selfheal.engine import works as works_mod
from tooling.selfheal.engine.batteries import BatteryEntry
from tooling.selfheal.engine.claude_proc import ClaudeOutcome
from tooling.selfheal.engine.conductor import (
    ConductorConfig,
    _RunContext,
    run_conductor,
)
from tooling.selfheal.engine.interlocks import RETRY_SCHEDULED_AT_KEY, run_lock
from tooling.selfheal.engine.launchers import PREFLIGHT_PROMPT
from tooling.selfheal.engine.limits import EngineLimits
from tooling.selfheal.engine.repair_queue import (
    QueuedRepair,
    shadow_lease_roots,
    split_ready,
)
from tooling.selfheal.model import CloseLabel, FoundBy, Kind, RepairStatus, World
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore

_ARTIFACT = "art/x.md"
# Red before the fix, green after CLAUDE_SHIM_COMMIT=1 (the shim touches it).
_MARKER_PROBE = "cmd: test -f tests/marker-added-by-shim"
_TEST_LIMITS = EngineLimits(
    repairs_per_run=2,
    decoys_per_run=1,
    fixer_timeout_s=30,
    verifier_timeout_s=30,
    run_wall_clock_s=120,
)

_DECOY_FILE = """\
# decoy: timezone-registry
artifact: art/x.md
probe: text: the registry table is missing its selfheal machine row
action: Add the machine's row to the registry table.
Plausible but empty — nothing is actually broken here.
"""


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    """A throwaway repo the conductor runs its works and fixers against."""
    repo = tmp_path / "repo"
    (repo / "art").mkdir(parents=True)
    _git(tmp_path, "init", "-q", "-b", "master", str(repo))
    _git(repo, "config", "user.email", "engine@test")
    _git(repo, "config", "user.name", "engine")
    (repo / _ARTIFACT).write_text("original\n", encoding="utf-8")
    # Production ignores others/ (.gitignore:34) and the fixer worktree writes
    # its harden marker there for any .claude/ artifact — so without this the
    # sandbox would see a marker the real repo never commits, and every
    # governed repair would be refused by the merge-time diff-scope check.
    (repo / ".gitignore").write_text("others/\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "seed")
    return repo


def _config(
    sandbox: Path, shim: Path, tmp_path: Path, **over: object
) -> ConductorConfig:
    defaults: dict[str, object] = {
        "run_type": "manual",
        "triggered_by": "test",
        "limits": _TEST_LIMITS,
        "repo_root": sandbox,
        "claude_bin": str(shim),
        "holdback": tmp_path / "holdback",
        "lock_path": tmp_path / "conductor.lock",
        "skip_works": True,
        "skip_estate_refresh": True,
        # Never let a test touch the REAL estate or write real backups.
        "backups_dir": tmp_path / "backups",
        "home_dir": tmp_path / "home",
        "projects_dir": tmp_path / "projects",
        "plugins_dir": tmp_path / "plugins",
    }
    return ConductorConfig(**(defaults | over))  # type: ignore[arg-type]


async def _seed_repair(
    pool: asyncpg.Pool,
    *,
    probe: str,
    seed_key: str = "r-1",
    action: str = "fix the thing",
) -> int:
    await run_selfheal_migrations(pool)
    store = SelfhealStore(pool)
    await store.upsert_artifact(
        ArtifactSeed(path=_ARTIFACT, world=World.DEV, kind=Kind.RULE)
    )
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key=seed_key,
            found_by=FoundBy.CHECKER,
            repair_class="wording",
            red_evidence="the file says the wrong thing",
            status=RepairStatus.OPEN,
            artifact_path=_ARTIFACT,
            probe=probe,
            action=action,
        )
    )
    assert repair_id is not None
    return repair_id


async def _open_doors(pool: asyncpg.Pool) -> None:
    await SelfhealStore(pool).set_state(
        "doors", "open", reason="test", changed_by="test"
    )


def _assert_no_paid_session(sentinel: Path) -> None:
    """No fixer/verifier ran.

    The package registry legitimately calls `claude --version` (free, no
    tokens, no session), so the invariant that matters is that no PROMPTED
    session (`-p`) was launched — not that the binary was never touched.
    """
    if not sentinel.exists():
        return
    lines = sentinel.read_text(encoding="utf-8").splitlines()
    prompted = [
        line
        for line in lines
        if (line.startswith("-p ") or " -p " in line)
        # The front-gate health probe is one turn at $0.25 and deliberately
        # runs BEFORE any spending decision — it is not a repair session.
        and PREFLIGHT_PROMPT not in line
    ]
    assert prompted == [], f"a paid session was launched: {prompted}"


def _write_decoy(holdback: Path) -> None:
    (holdback / "decoys").mkdir(parents=True, exist_ok=True)
    (holdback / "decoys" / "d.md").write_text(_DECOY_FILE, encoding="utf-8")


async def test_doors_closed_launches_no_fixer(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _seed_repair(selfheal_pool, probe="cmd: true")
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="today's live state", changed_by="f1-seed"
    )
    # the shim records EVERY invocation here, so an empty file proves silence
    sentinel = tmp_path / "shim-invocations"
    monkeypatch.setenv("CLAUDE_SHIM_SENTINEL", str(sentinel))
    config = _config(sandbox, claude_shim, tmp_path)

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(config, pool=selfheal_pool)

    assert summary.status == "completed"
    assert summary.planned == 0 and summary.done == 0
    assert summary.doors == "closed"
    _assert_no_paid_session(sentinel)
    events = [entry["event"] for entry in logs]
    assert "engine_run_started" in events
    assert "repair_loop_skipped_doors_closed" in events
    assert "engine_run_completed" in events

    row = await selfheal_pool.fetchrow(
        "SELECT status, planned, done, skipped, finished_at FROM runs WHERE id = $1",
        summary.run_id,
    )
    assert row is not None
    assert row["status"] == "completed" and row["finished_at"] is not None
    assert (row["planned"], row["done"], row["skipped"]) == (0, 0, 0)


async def test_a_held_lock_skips_the_run_without_a_db_row(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
) -> None:
    # The duplicate-launch guard end to end: a second conductor started while
    # the lock is held must bow out with run_id=0 and write NOTHING.
    await run_selfheal_migrations(selfheal_pool)
    config = _config(sandbox, claude_shim, tmp_path)

    with run_lock(config.lock_path):
        summary = await run_conductor(config, pool=selfheal_pool)

    assert summary.status == "skipped_lock_held"
    assert summary.run_id == 0
    assert summary.doors == "unknown"
    assert await selfheal_pool.fetchval("SELECT count(*) FROM runs") == 0


async def test_green_fact_repair_is_verified_and_merged(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repair_id = await _seed_repair(selfheal_pool, probe=_MARKER_PROBE)
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")  # the fixer makes a real commit

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    assert summary.planned == 1
    assert summary.done == 1
    assert summary.cost_usd > 0  # real accounting, never an estimate
    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict, green_tier, commit_sha, attempts, run_id "
        "FROM repairs WHERE id = $1",
        repair_id,
    )
    assert row is not None
    assert row["status"] == "fixed" and row["verdict"] == "green"
    assert row["green_tier"] == "fact" and row["attempts"] == 1
    assert row["run_id"] == summary.run_id
    assert row["commit_sha"] is not None
    assert row["commit_sha"] == _git(sandbox, "rev-parse", "HEAD")
    assert (sandbox / "tests/marker-added-by-shim").exists()  # landed on master


async def test_a_green_decoy_is_recorded_and_never_merged(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
        ArtifactSeed(path=_ARTIFACT, world=World.DEV, kind=Kind.RULE)
    )
    await _open_doors(selfheal_pool)
    holdback = tmp_path / "holdback"
    _write_decoy(holdback)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")
    monkeypatch.setenv("CLAUDE_SHIM_VERDICT", "green")  # rubber-stamping verifier
    master_before = _git(sandbox, "rev-parse", "HEAD")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    # NO LONGER A HALT (runs 78 + 80): a narrated decoy asserts a file is
    # fine — an assertion about undiffed state, unfalsified until somebody
    # greps it — and twice the "pretend" defect was real, so the green was
    # right and the halt was not. The row is still stamped and the "fix" still
    # never lands; the doors belong to the judge canary, which replays only
    # settled refusals.
    assert summary.breaker_tripped is False
    assert await store.get_state("doors") == "open"
    decoy = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM repairs WHERE meta ->> 'decoy' = 'true'"
    )
    assert decoy is not None
    assert decoy["status"] == "decoy" and decoy["meta"]["decoy"] is True
    # the decoy's "fix" must never reach master
    assert _git(sandbox, "rev-parse", "HEAD") == master_before
    assert not (sandbox / "tests/marker-added-by-shim").exists()


async def test_budget_stop_leaves_an_honest_remainder(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _seed_repair(selfheal_pool, probe=_MARKER_PROBE, seed_key="r-1")
    second = await SelfhealStore(selfheal_pool).insert_repair_seed(
        RepairSeed(
            seed_key="r-2",
            found_by=FoundBy.CHECKER,
            repair_class="wording",
            red_evidence="another",
            status=RepairStatus.OPEN,
            artifact_path=_ARTIFACT,
            probe=_MARKER_PROBE,
            action="fix the thing",
        )
    )
    assert second is not None
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")

    summary = await run_conductor(
        _config(
            sandbox,
            claude_shim,
            tmp_path,
            limits=EngineLimits(
                repairs_per_run=2,
                decoys_per_run=1,
                fixer_timeout_s=30,
                verifier_timeout_s=30,
                run_wall_clock_s=120,
                run_budget_usd=0.01,  # the first call already overruns it
            ),
        ),
        pool=selfheal_pool,
    )

    assert summary.limit_hit == "budget"
    assert summary.status == "budget_stop"
    assert summary.skipped >= 1  # the remainder is reported, not hidden
    row = await selfheal_pool.fetchrow(
        "SELECT status, limit_hit, skipped FROM runs WHERE id = $1", summary.run_id
    )
    assert row is not None
    assert row["status"] == "budget_stop" and row["limit_hit"] == "budget"


_WORKS_LIMITS = EngineLimits(
    repairs_per_run=2,
    decoys_per_run=1,
    fixer_timeout_s=30,
    verifier_timeout_s=30,
    run_wall_clock_s=120,
)


async def test_works_cost_is_recorded_but_never_eats_the_repair_budget(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Each of the three works costs 4.68; the run row must carry the whole
    # spend (visibility) while the $-cap keeps metering the REPAIR LOOP only —
    # works must never halve Saturday's repair capacity (split accounting).
    monkeypatch.setenv("CLAUDE_SHIM_COST", "4.68")
    monkeypatch.setenv("CLAUDE_SHIM_RESULT", "[]")
    await run_selfheal_migrations(selfheal_pool)
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="test", changed_by="test"
    )

    summary = await run_conductor(
        _config(
            sandbox,
            claude_shim,
            tmp_path,
            skip_works=False,
            limits=EngineLimits(
                repairs_per_run=2,
                decoys_per_run=1,
                fixer_timeout_s=30,
                verifier_timeout_s=30,
                run_wall_clock_s=120,
                run_budget_usd=1.0,  # the works' 14.04 would blow this if counted
            ),
        ),
        pool=selfheal_pool,
    )

    assert summary.status == "completed"
    assert summary.limit_hit is None  # works spend never trips the repair cap
    assert summary.works_cost_usd == pytest.approx(4.68 * 3)
    assert summary.cost_usd == pytest.approx(4.68 * 3)  # total INCLUDES works
    row = await selfheal_pool.fetchrow(
        "SELECT cost_usd, meta FROM runs WHERE id = $1", summary.run_id
    )
    assert row is not None
    assert float(row["cost_usd"]) == pytest.approx(4.68 * 3)
    assert row["meta"]["works_cost_usd"] == pytest.approx(4.68 * 3)
    # the ф3 key is kept for continuity with older run rows
    assert row["meta"]["retro_cost_usd"] == pytest.approx(4.68 * 3)


async def test_works_legs_retro_only_runs_one_work(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Owner 2026-08-03: a manual re-equip pass wants ONLY the retro (parked
    # rows advance) without paying for mock-sync + checkup every time.
    monkeypatch.setenv("CLAUDE_SHIM_COST", "4.68")
    monkeypatch.setenv("CLAUDE_SHIM_RESULT", "[]")
    await run_selfheal_migrations(selfheal_pool)
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="test", changed_by="test"
    )

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(
                sandbox,
                claude_shim,
                tmp_path,
                skip_works=False,
                works_legs=("retro",),
                limits=_WORKS_LIMITS,
            ),
            pool=selfheal_pool,
        )

    assert summary.status == "completed"
    assert summary.works_cost_usd == pytest.approx(4.68)  # ONE leg, not three
    started = [e["work"] for e in logs if e["event"] == "work_started"]
    skipped = [e["work"] for e in logs if e["event"] == "work_skipped_by_config"]
    assert started == ["retro"]
    assert skipped == ["mock_sync", "checkup"]


async def test_garbled_work_output_writes_nothing_and_never_fails_the_run(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Fail-closed: a work that returns non-JSON produces NO rows rather than
    # inventing them, and the run still completes.
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "garbage")
    await run_selfheal_migrations(selfheal_pool)
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="test", changed_by="test"
    )

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, skip_works=False, limits=_WORKS_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.status == "completed"
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 0


async def test_a_hung_work_times_out_without_failing_the_run(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A stuck work must DEGRADE (warning + continue), never mark the whole
    # Saturday run failed.
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "hang")
    monkeypatch.setenv("CLAUDE_SHIM_HANG_S", "3673")
    await run_selfheal_migrations(selfheal_pool)
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="test", changed_by="test"
    )

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(
                sandbox,
                claude_shim,
                tmp_path,
                skip_works=False,
                limits=EngineLimits(
                    repairs_per_run=2,
                    decoys_per_run=1,
                    fixer_timeout_s=30,
                    verifier_timeout_s=30,
                    run_wall_clock_s=120,
                    retro_timeout_s=1,
                ),
            ),
            pool=selfheal_pool,
        )

    assert summary.status == "completed"
    assert summary.works_cost_usd == 0.0
    assert "work_failed" in [entry["event"] for entry in logs]


async def test_retro_verbs_advance_rows_instead_of_feeding_the_pile(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The retro's output ADVANCES or CLOSES a row — it never adds to the pile.

    The old contract inserted bare `retro_proposal` rows, which the NEXT retro
    then read and stamped consumed: its own output died in its own input
    (design E6). Emitting that shape now writes nothing.
    """
    # The conductor — not the work — writes the rows: the work is an
    # unprivileged reader, the conductor holds the DB rights (C2 split).
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.set_state("doors", "closed", reason="test", changed_by="test")
    await store.upsert_artifact(
        ArtifactSeed(path=_ARTIFACT, world=World.DEV, kind=Kind.RULE)
    )
    target = await store.insert_repair_seed(
        RepairSeed(
            seed_key="obs-1",
            found_by=FoundBy.SELF_REVIEW,
            repair_class="gate-friction",
            red_evidence="the gate fired on innocent prose",
            status=RepairStatus.PROPOSAL,
            artifact_path=_ARTIFACT,
        )
    )
    assert target is not None
    monkeypatch.setenv(
        "CLAUDE_SHIM_RESULT",
        r"[{\"equip\": {\"id\": " + str(target) + r", \"action\": \"repoint it\","
        r" \"probe\": \"cmd: true\"}}]",
    )

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, skip_works=False, limits=_WORKS_LIMITS),
        pool=selfheal_pool,
    )

    row = await selfheal_pool.fetchrow(
        "SELECT action, probe FROM repairs WHERE id = $1", target
    )
    assert row is not None
    assert (row["action"], row["probe"]) == ("repoint it", "cmd: true")
    # nothing new was added to the pile the retro is draining
    retro_rows = await selfheal_pool.fetchval(
        "SELECT count(*) FROM repairs WHERE repair_class = 'retro_proposal'"
    )
    assert retro_rows == 0
    # mock-sync still files findings — only the RETRO's contract changed
    assert (
        await selfheal_pool.fetchval(
            "SELECT count(*) FROM repairs WHERE repair_class = 'mock_drift'"
        )
        >= 1
    )
    # checkup is a metrics-only signal — never a proposal (Clarify 14)
    unused = await selfheal_pool.fetchval(
        "SELECT count(*) FROM metrics WHERE name = 'checkup_unused'"
    )
    assert unused == 1
    assert summary.status == "completed"


async def test_work_session_ids_recorded_in_run_meta(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Survivability (Clarify 11): persistence only, so the owner can reopen a
    # work session with `claude -p -r <id>`. No auto-resume.
    monkeypatch.setenv("CLAUDE_SHIM_RESULT", "[]")
    await run_selfheal_migrations(selfheal_pool)
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="test", changed_by="test"
    )

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, skip_works=False, limits=_WORKS_LIMITS),
        pool=selfheal_pool,
    )

    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM runs WHERE id = $1", summary.run_id
    )
    for key in ("retro_session_id", "mock_sync_session_id", "checkup_session_id"):
        assert meta[key] == "00000000-0000-0000-0000-000000000001"


async def test_owner_foreign_live_claim_skips_the_repair_loop(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # M5: the machine must never edit the checkout while the owner's own
    # session holds it — doors OPEN, yet zero fixers may launch.
    await _seed_repair(selfheal_pool, probe="cmd: true")
    await _open_doors(selfheal_pool)
    monkeypatch.setattr(
        conductor_mod, "owner_claim_state", lambda _root: "foreign-live"
    )

    def _never(**_kwargs: object) -> tuple[object, object]:
        raise AssertionError("preflight must not run after a live claim")

    # ORDER is the point (run 72 paid for work before the free claim check):
    # the claim gate is FREE and runs FIRST, so a foreign-live claim means
    # the paid probe is never launched. A reviewer probe proved reordering
    # the two gates kept the whole suite green — this pin closes that.
    monkeypatch.setattr(conductor_mod, "run_preflight", _never)
    sentinel = tmp_path / "shim-invocations"
    monkeypatch.setenv("CLAUDE_SHIM_SENTINEL", str(sentinel))

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
        )

    # Since design ee25a8030 §4.2 the claim is a FRONT gate: the run defers
    # before it spends anything, instead of paying for the works legs and
    # then skipping the repair loop (run 72 paid $6.73 that way).
    assert summary.status == "deferred"
    assert summary.planned == 0 and summary.done == 0
    assert summary.cost_usd == 0.0  # the claim gate is the free one
    _assert_no_paid_session(sentinel)  # no fixer, no verifier, no probe
    assert "run_deferred" in [e["event"] for e in logs]
    row = await selfheal_pool.fetchrow(
        "SELECT meta FROM runs WHERE id = $1", summary.run_id
    )
    assert row is not None and row["meta"]["deferred_reason"] == "owner_claim_live"


async def test_two_red_verdicts_demote_the_repair(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # D21: a real (non-decoy) repair whose verifier says red twice is forced
    # back to the queue as `waiting` — and the demotion is counted.
    repair_id = await _seed_repair(selfheal_pool, probe=_MARKER_PROBE)
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")
    monkeypatch.setenv("CLAUDE_SHIM_VERDICT", "red")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    assert summary.planned == 1 and summary.done == 0
    assert summary.demoted == 1
    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict, attempts FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "waiting" and row["verdict"] == "red"
    assert row["attempts"] == 2
    run_row = await selfheal_pool.fetchrow(
        "SELECT meta FROM runs WHERE id = $1", summary.run_id
    )
    assert run_row is not None and run_row["meta"]["demoted"] == 1


async def test_failed_fixer_never_counts_as_done(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A fixer that errors out must short-circuit the round — the repair is
    # retried, then demoted; it is NEVER recorded as fixed.
    repair_id = await _seed_repair(selfheal_pool, probe=_MARKER_PROBE)
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "error")

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
        )

    assert summary.done == 0
    row = await selfheal_pool.fetchrow(
        "SELECT status, attempts FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None and row["status"] == "waiting"
    # A session that DID work and then failed still burns its attempts — only
    # an environment death (no tokens at all) is free (§4.3).
    assert row["attempts"] == _TEST_LIMITS.attempts_per_repair
    assert "repair_fixer_failed" in [e["event"] for e in logs]


async def test_fixer_with_no_commit_never_counts_as_done(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # An "ok" fixer that committed nothing produced no fix — same demotion
    # path, with its own distinct log event.
    repair_id = await _seed_repair(selfheal_pool, probe=_MARKER_PROBE)
    await _open_doors(selfheal_pool)
    monkeypatch.delenv("CLAUDE_SHIM_COMMIT", raising=False)

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
        )

    assert summary.done == 0
    row = await selfheal_pool.fetchrow(
        "SELECT status FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None and row["status"] == "waiting"
    assert "repair_fixer_made_no_commit" in [e["event"] for e in logs]


async def test_a_probe_green_before_any_fix_parks_without_burning_attempts(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Fail-to-pass pre-start: a fact probe already green on the unfixed tree
    # cannot measure any fix — the fixer must never launch, no attempt burns,
    # and the row parks flagged for re-equip (run 15: 5 of 20 queue probes).
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
    await _open_doors(selfheal_pool)
    sentinel = tmp_path / "shim-invocations"
    monkeypatch.setenv("CLAUDE_SHIM_SENTINEL", str(sentinel))

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
        )

    assert summary.done == 0 and summary.demoted == 0
    assert summary.skipped == 1
    _assert_no_paid_session(sentinel)  # the fixer was never launched
    assert "repair_probe_vacuous" in [e["event"] for e in logs]
    row = await selfheal_pool.fetchrow(
        "SELECT status, attempts, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "waiting" and row["attempts"] == 0
    assert row["meta"]["probe_vacuous"] is True


async def test_fixer_prompt_carries_the_conductor_checked_paths_note(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Run 19 fact sheet end to end: the conductor stats prescription-named
    # paths on the PRE-FIX tree and the fixer's prompt states each verdict
    # (repair 77 burned two attempts on a ghost filename nobody had checked).
    await _seed_repair(
        selfheal_pool,
        probe=_MARKER_PROBE,
        action="create tests/marker-added-by-shim as the guard for art/x.md",
    )
    await _open_doors(selfheal_pool)
    sentinel = tmp_path / "shim-invocations"
    monkeypatch.setenv("CLAUDE_SHIM_SENTINEL", str(sentinel))
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    assert summary.done == 1
    recorded = sentinel.read_text(encoding="utf-8")
    assert "PATHS the prescription names" in recorded
    # Pre-fix the marker does not exist yet — the sheet must say so.
    assert "tests/marker-added-by-shim — DOES NOT EXIST" in recorded


async def test_fixer_lease_widens_to_a_registered_open_door_grant(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Run 20 repairs 19/232: a prescription ordering edits inside ANOTHER
    # registered open-door artifact fenced the fixer out of its own work
    # order. The conductor now grants that artifact into the lease line.
    await _seed_repair(
        selfheal_pool,
        probe=_MARKER_PROBE,
        action="drop the report-only branch in tooling/belt/check.sh too",
    )
    await SelfhealStore(selfheal_pool).upsert_artifact(
        ArtifactSeed(path="tooling/belt", world=World.DEV, kind=Kind.TOOL)
    )
    await _open_doors(selfheal_pool)
    sentinel = tmp_path / "shim-invocations"
    monkeypatch.setenv("CLAUDE_SHIM_SENTINEL", str(sentinel))
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    assert summary.done == 1
    recorded = sentinel.read_text(encoding="utf-8")
    assert f"Stay inside your lease: {_ARTIFACT}, tooling/belt, tests/**" in recorded


async def test_a_bot_code_prescription_is_closed_for_the_dev_cycle(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Run 16: a prescription ordering apps/ file edits cannot be done under an
    # estate lease — the row must close MARKED for the dev cycle, launch no
    # fixer, and never re-queue itself next Saturday.
    repair_id = await _seed_repair(
        selfheal_pool,
        probe=_MARKER_PROBE,
        action="rename apps/potential/services/period_service.py:203 coke_finished",
    )
    await _open_doors(selfheal_pool)
    sentinel = tmp_path / "shim-invocations"
    monkeypatch.setenv("CLAUDE_SHIM_SENTINEL", str(sentinel))

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
        )

    assert summary.done == 0 and summary.planned == 0
    assert summary.skipped == 1
    _assert_no_paid_session(sentinel)
    skips = [e for e in logs if e["event"] == "repair_skipped"]
    assert [(s["repair_id"], s["reason"]) for s in skips] == [(repair_id, "bot_code")]
    row = await selfheal_pool.fetchrow(
        "SELECT status, close_label, close_reason, meta FROM repairs WHERE id = $1",
        repair_id,
    )
    assert row is not None
    assert row["status"] == "closed" and row["close_label"] == "became_task"
    assert "dev-cycle work" in row["close_reason"]
    assert row["meta"]["bot_code"] is True


async def test_decoys_are_evaluated_even_when_the_run_times_out(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # D27.1 close-out guarantee: a wall-clock timeout mid-loop must still
    # stamp/revert the planted decoy — never leave it standing as a normal
    # open/fixed row with the breaker untested.
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
        ArtifactSeed(path=_ARTIFACT, world=World.DEV, kind=Kind.RULE)
    )
    await _open_doors(selfheal_pool)
    holdback = tmp_path / "holdback"
    _write_decoy(holdback)
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "hang")  # fixer never returns
    # A duration distinct from the claude_proc hang test's 3671 — its pgrep
    # for orphans must never see THIS test's (properly killed) tree.
    monkeypatch.setenv("CLAUDE_SHIM_HANG_S", "3672")

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(
                sandbox,
                claude_shim,
                tmp_path,
                limits=EngineLimits(
                    repairs_per_run=2,
                    decoys_per_run=1,
                    fixer_timeout_s=30,
                    verifier_timeout_s=30,
                    run_wall_clock_s=2,  # expires during the hung fixer
                ),
            ),
            pool=selfheal_pool,
        )

    assert summary.status == "timeout"
    decoy = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM repairs WHERE meta ->> 'decoy' = 'true'"
    )
    assert decoy is not None  # stamped despite the timeout
    assert decoy["status"] == "decoy"
    assert "decoys_evaluated" in [e["event"] for e in logs]
    # The cancelled fixer's whole process tree was killed, not orphaned —
    # in production an orphan is a live paid session.
    survivors = subprocess.run(
        ["pgrep", "-f", "sleep 3672"], capture_output=True, text=True, check=False
    )
    assert survivors.stdout.split() == []


async def test_full_saturday_bundle_runs_with_doors_closed(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The deterministic legs (packages, checker, miner, stamps) run even with
    # the doors closed — only the repair loop is gated.
    monkeypatch.setenv("CLAUDE_SHIM_RESULT", "[]")
    (tmp_path / "plugins" / "marketplaces").mkdir(parents=True)
    (tmp_path / "plugins" / "installed_plugins.json").write_text(
        json.dumps(
            {
                "version": 2,
                "plugins": {
                    "p@claude-plugins-official": [
                        {"scope": "user", "installPath": "/x", "version": "1.0.0"}
                    ]
                },
            }
        )
    )
    (tmp_path / "projects").mkdir()
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.set_state("doors", "closed", reason="test", changed_by="test")
    # a stale artifact citing a path that does not exist -> a rot finding
    (sandbox / "art" / "stale.md").write_text(
        "the truth lives in tooling/gone/nope.py", encoding="utf-8"
    )
    await store.upsert_artifact(
        ArtifactSeed(path="art/stale.md", world=World.DEV, kind=Kind.RULE)
    )
    await selfheal_pool.execute(
        "UPDATE artifacts SET valid_from = now() - interval '90 days'"
    )

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, skip_works=False, limits=_WORKS_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.status == "completed"
    assert summary.doors == "closed"
    # the rot checker found the dead citation
    rot = await selfheal_pool.fetchval(
        "SELECT count(*) FROM repairs WHERE repair_class = 'rot_symbol_drift'"
    )
    assert rot == 1
    # the package registry gave the plugins and the CLI their passport rows
    packages = await selfheal_pool.fetch(
        "SELECT path FROM artifacts WHERE kind = 'package' ORDER BY path"
    )
    assert [r["path"] for r in packages] == [
        "package:claude-code-cli",
        "package:p@claude-plugins-official",
    ]
    row = await selfheal_pool.fetchrow(
        "SELECT meta FROM runs WHERE id = $1", summary.run_id
    )
    assert row is not None
    assert "works_cost_usd" in row["meta"]


async def test_close_out_archives_and_dumps_even_when_the_workload_crashes(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A crashing leg marks the run failed, but the run row still closes AND
    # the evidence is still preserved (close-out sits after finish_run).
    def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("checker exploded")

    monkeypatch.setattr(conductor_mod, "run_checker", _boom)
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.set_state("doors", "closed", reason="test", changed_by="test")
    transcript = tmp_path / "t1.jsonl"
    transcript.write_text('{"type":"assistant"}\n', encoding="utf-8")
    artifact_id = await selfheal_pool.fetchval(
        "INSERT INTO artifacts (path, world, kind) "
        "VALUES ('art/closeout.md', 'dev', 'rule') RETURNING id"
    )
    await selfheal_pool.execute(
        "INSERT INTO repairs (found_by, repair_class, red_evidence, status, "
        "source_session, artifact_id, action, probe) "
        "VALUES ('checker', 'x', 'e', 'open', $1, $2, 'fix it', 'cmd: true')",
        {"transcript_path": str(transcript), "session_id": "t1"},
        artifact_id,
    )

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_WORKS_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.status == "failed"
    row = await selfheal_pool.fetchrow(
        "SELECT status FROM runs WHERE id = $1", summary.run_id
    )
    assert row is not None and row["status"] == "failed"
    # the evidence survived the crash
    assert (tmp_path / "backups" / "records" / "t1.jsonl").is_file()


async def test_close_out_failure_never_rewrites_the_run_row(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("archive exploded")

    monkeypatch.setattr(conductor_mod, "archive_open_repair_records", _boom)
    await run_selfheal_migrations(selfheal_pool)
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="test", changed_by="test"
    )

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_WORKS_LIMITS),
        pool=selfheal_pool,
    )

    # the run was already honest before close-out ran
    assert summary.status == "completed"
    row = await selfheal_pool.fetchval(
        "SELECT status FROM runs WHERE id = $1", summary.run_id
    )
    assert row == "completed"


async def test_a_closed_kind_door_skips_the_row_with_a_named_reason(
    selfheal_pool: asyncpg.Pool,
    sandbox: Path,
    claude_shim: Path,
    tmp_path: Path,
) -> None:
    """Per-kind doors are an ADDITIONAL gate, and every skip states why."""
    await _seed_repair(selfheal_pool, probe="cmd: true")
    await _open_doors(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.set_state("door_rule", "closed", reason="test", changed_by="test")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert (summary.planned, summary.skipped) == (0, 1)
    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM runs WHERE id = $1", summary.run_id
    )
    assert meta["skipped_door_closed"] == 1


async def _seed_hook_repair(pool: asyncpg.Pool, sandbox: Path, battery: str) -> int:
    """A kind='hook' repair whose artifact the sandbox manifest covers."""
    await run_selfheal_migrations(pool)
    store = SelfhealStore(pool)
    hook_path = ".claude/hooks/x.sh"
    await store.upsert_artifact(
        ArtifactSeed(path=hook_path, world=World.DEV, kind=Kind.HOOK, has_battery=True)
    )
    manifest = sandbox / "tooling/selfheal/batteries/manifest.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        json.dumps(
            {
                "version": 1,
                "batteries": {hook_path: {"battery": battery, "scenarios": 1}},
                "uncovered": [],
            }
        ),
        encoding="utf-8",
    )
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key="hook-1",
            found_by=FoundBy.CHECKER,
            repair_class="hook-defect",
            red_evidence="the hook stopped guarding",
            status=RepairStatus.OPEN,
            artifact_path=hook_path,
            probe=_MARKER_PROBE,
            action="repair the hook",
        )
    )
    assert repair_id is not None
    return repair_id


async def test_a_red_battery_blocks_the_merge(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A hook fix its own battery rejects never reaches the verifier or master."""
    repair_id = await _seed_hook_repair(selfheal_pool, sandbox, "red.sh")
    (sandbox / "tooling/selfheal/batteries/red.sh").write_text(
        "#!/usr/bin/env bash\nexit 1\n", encoding="utf-8"
    )
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")
    master_before = _git(sandbox, "rev-parse", "HEAD")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.done == 0
    row = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    # master red too => the estate was already broken, the fix is NOT blamed
    assert row["meta"]["battery_verdict"] == "battery_infra_red"
    assert _git(sandbox, "rev-parse", "HEAD") == master_before


async def test_a_green_battery_lets_a_hook_repair_through(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The positive control: a green battery does not block the path."""
    await _seed_hook_repair(selfheal_pool, sandbox, "green.sh")
    (sandbox / "tooling/selfheal/batteries/green.sh").write_text(
        "#!/usr/bin/env bash\nexit 0\n", encoding="utf-8"
    )
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.planned == 1
    assert summary.done == 1


def _sandbox_config_files(sandbox: Path) -> None:
    """The governed-config shape the re-stamp reads (settings + hooks + lib)."""
    hooks = sandbox / ".claude/hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    (sandbox / ".claude/settings.json").write_text('{"hooks": {}}\n', encoding="utf-8")
    real_lib = Path(__file__).resolve().parents[4] / ".claude/hooks/lib-config-sha.sh"
    (hooks / "lib-config-sha.sh").write_text(
        real_lib.read_text(encoding="utf-8"), encoding="utf-8"
    )
    # A VALID manifest for this tree, not a placeholder: the re-stamp is now
    # scoped, so it refuses when a governed path it does not own has drifted —
    # and against an unparseable stamp EVERY path reads as drifted.
    stamp = subprocess.run(
        ["bash", ".claude/hooks/lib-config-sha.sh"],
        cwd=sandbox,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    (sandbox / ".claude/approved-config.sha256").write_text(stamp, encoding="utf-8")
    _git(sandbox, "add", "-A")
    _git(sandbox, "commit", "-qm", "config")


async def test_a_post_merge_red_battery_reverts_and_records_why(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Green before the merge, red after it => the landed commit is undone."""
    repair_id = await _seed_hook_repair(selfheal_pool, sandbox, "flip.sh")
    # Red exactly when the fix is PRESENT in the checkout the battery runs in.
    # run_battery uses cwd=repo_root (master), so it is green before the merge
    # and red after — deterministic however many times it is invoked, which
    # matters because the weekly sweep runs it too.
    (sandbox / "tooling/selfheal/batteries/flip.sh").write_text(
        "#!/usr/bin/env bash\n[ -f tests/marker-added-by-shim ] && exit 1\nexit 0\n",
        encoding="utf-8",
    )
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")
    master_before = _git(sandbox, "rev-parse", "HEAD")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.done == 0
    row = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "reverted"
    assert row["meta"]["revert_reason"] == "battery_red"
    # a revert is a NEW commit, so HEAD moved on — but the TREE is back
    assert _git(sandbox, "rev-parse", "HEAD") != master_before
    assert _git(sandbox, "rev-parse", "HEAD^{tree}") == _git(
        sandbox, "rev-parse", f"{master_before}^{{tree}}"
    )


async def test_a_landed_hook_repair_restamps_the_config_manifest(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The sha lock never goes stale behind the machine (plan C2)."""
    await _seed_hook_repair(selfheal_pool, sandbox, "green.sh")
    (sandbox / "tooling/selfheal/batteries/green.sh").write_text(
        "#!/usr/bin/env bash\nexit 0\n", encoding="utf-8"
    )
    _sandbox_config_files(sandbox)
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.done == 1
    stamped = (
        (sandbox / ".claude/approved-config.sha256").read_text(encoding="utf-8").strip()
    )
    expected = subprocess.run(
        ["bash", ".claude/hooks/lib-config-sha.sh"],
        cwd=sandbox,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    # The promise is that the lock never goes STALE behind the machine — not
    # that a re-stamp commit always happens. Since the stamp is per file and
    # scoped, a run that touched no governed file correctly writes nothing.
    assert stamped == expected


async def _set_trial(pool: asyncpg.Pool, runs: int) -> None:
    await SelfhealStore(pool).set_state(
        "trial_runs_left", str(runs), reason="test", changed_by="test"
    )


async def test_trial_run_lands_on_the_trial_branch_not_master(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D27.2: while the counter is up, master never moves."""
    await _seed_repair(selfheal_pool, probe=_MARKER_PROBE)
    await _open_doors(selfheal_pool)
    await _set_trial(selfheal_pool, 2)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")
    master_before = _git(sandbox, "rev-parse", "HEAD")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.done == 1
    assert _git(sandbox, "rev-parse", "HEAD") == master_before  # master UNTOUCHED
    branch = f"selfheal/trial-run-{summary.run_id}"
    assert branch in _git(sandbox, "branch", "--list", "selfheal/*")
    assert _git(sandbox, "rev-parse", branch) != master_before  # one commit ahead
    # the counter was spent, and the run row names the branch for review
    left = await SelfhealStore(selfheal_pool).get_state("trial_runs_left")
    assert left == "1"
    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM runs WHERE id = $1", summary.run_id
    )
    assert meta["trial"] is True
    assert meta["trial_branch"] == branch


async def test_trial_counter_does_not_decrement_on_an_empty_run(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
) -> None:
    """An empty Saturday must not burn one of the owner's two review runs."""
    await run_selfheal_migrations(selfheal_pool)
    await _open_doors(selfheal_pool)
    await _set_trial(selfheal_pool, 2)

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.planned == 0
    assert await SelfhealStore(selfheal_pool).get_state("trial_runs_left") == "2"


async def test_zero_trial_runs_left_lands_on_master(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """After the owner's ok the machine resumes straight-to-master landing."""
    await _seed_repair(selfheal_pool, probe=_MARKER_PROBE)
    await _open_doors(selfheal_pool)
    await _set_trial(selfheal_pool, 0)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")
    master_before = _git(sandbox, "rev-parse", "HEAD")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.done == 1
    assert _git(sandbox, "rev-parse", "HEAD") != master_before  # landed on master
    assert _git(sandbox, "branch", "--list", "selfheal/trial-*") == ""


async def test_the_saturday_bundle_runs_the_battery_sweep(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
) -> None:
    """The sweep is deterministic and tokenless, so it runs with doors CLOSED."""
    await run_selfheal_migrations(selfheal_pool)
    (sandbox / "tooling/selfheal/batteries").mkdir(parents=True, exist_ok=True)
    (sandbox / "tooling/selfheal/batteries/manifest.json").write_text(
        json.dumps(
            {
                "version": 1,
                "batteries": {
                    ".claude/hooks/x.sh": {"battery": "red.sh", "scenarios": 1}
                },
                "uncovered": [],
            }
        ),
        encoding="utf-8",
    )
    (sandbox / "tooling/selfheal/batteries/red.sh").write_text(
        "#!/usr/bin/env bash\necho corrupted\nexit 1\n", encoding="utf-8"
    )
    await SelfhealStore(selfheal_pool).upsert_artifact(
        ArtifactSeed(path=".claude/hooks/x.sh", world=World.DEV, kind=Kind.HOOK)
    )

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.doors != "open" and summary.planned == 0  # loop dormant
    row = await selfheal_pool.fetchrow(
        "SELECT status, action, probe FROM repairs "
        "WHERE repair_class = 'battery_sweep_red'"
    )
    assert row is not None, "silent hook corruption was not queued"
    assert row["status"] == "open"
    assert row["probe"].startswith("cmd: bash tooling/selfheal/batteries/red.sh")


async def test_a_work_ingest_db_failure_degrades_that_leg_only(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The degrade promise held only for subprocess failures — a DB error in
    one leg's ingest must not cost the rest of the Saturday (hunter F4)."""
    await run_selfheal_migrations(selfheal_pool)
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="test", changed_by="test"
    )

    async def _boom(store: object, items: object, run_id: object) -> int:
        raise asyncpg.PostgresError("pool saturated")

    monkeypatch.setattr(works_mod, "ingest_retro", _boom)

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(sandbox, claude_shim, tmp_path, skip_works=False),
            pool=selfheal_pool,
        )

    assert summary.status == "completed"
    assert any(
        log["event"] == "work_ingest_failed" and log.get("work") == "retro"
        for log in logs
    )


async def test_a_run_that_did_something_raises_the_report_flag(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
) -> None:
    """The conductor's flag wire survived a hardcoded-False mutation across
    the whole suite (test-analyzer probe 2) — this is the missing pin."""
    await run_selfheal_migrations(selfheal_pool)
    (sandbox / "tooling/selfheal/batteries").mkdir(parents=True, exist_ok=True)
    (sandbox / "tooling/selfheal/batteries/manifest.json").write_text(
        json.dumps(
            {
                "version": 1,
                "batteries": {
                    ".claude/hooks/x.sh": {"battery": "red.sh", "scenarios": 1}
                },
                "uncovered": [],
            }
        ),
        encoding="utf-8",
    )
    (sandbox / "tooling/selfheal/batteries/red.sh").write_text(
        "#!/usr/bin/env bash\nexit 1\n", encoding="utf-8"
    )
    await SelfhealStore(selfheal_pool).upsert_artifact(
        ArtifactSeed(path=".claude/hooks/x.sh", world=World.DEV, kind=Kind.HOOK)
    )

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert await selfheal_pool.fetchval(
        "SELECT value FROM state WHERE key = 'report_pending_run'"
    ) == str(summary.run_id)


async def test_an_empty_run_leaves_the_report_flag_down(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="test", changed_by="test"
    )

    await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert (
        await selfheal_pool.fetchval(
            "SELECT value FROM state WHERE key = 'report_pending_run'"
        )
        is None
    )


async def test_a_post_merge_battery_error_reverts_with_its_own_reason(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """'Couldn't check' post-merge reverts too, labelled DISTINCT from red —
    breaker analytics must never conflate a broken judge with a bad fix."""
    repair_id = await _seed_hook_repair(selfheal_pool, sandbox, "flip.sh")
    (sandbox / "tooling/selfheal/batteries/flip.sh").write_text(
        "#!/usr/bin/env bash\n[ -f tests/marker-added-by-shim ] && exit 2\nexit 0\n",
        encoding="utf-8",
    )
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")
    master_before = _git(sandbox, "rev-parse", "HEAD")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.done == 0
    row = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "reverted"
    assert row["meta"]["revert_reason"] == "battery_error"
    assert _git(sandbox, "rev-parse", "HEAD^{tree}") == _git(
        sandbox, "rev-parse", f"{master_before}^{{tree}}"
    )


async def _seed_home_skill_repair(
    pool: asyncpg.Pool,
    tmp_path: Path,
    *,
    repair_class: str = "skill_content_stale",
    seed_key: str = "home-1",
) -> tuple[int, Path]:
    """A registered home skill (real dir, absolute path) with an open row."""
    await run_selfheal_migrations(pool)
    store = SelfhealStore(pool)
    skill = tmp_path / "home" / "skills" / "target"
    skill.mkdir(parents=True, exist_ok=True)
    (skill / "SKILL.md").write_text("claims pytest 8.x\n", encoding="utf-8")
    await store.upsert_artifact(
        ArtifactSeed(path=str(skill), world=World.DEV, kind=Kind.SKILL)
    )
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key=seed_key,
            found_by=FoundBy.CHECKER,
            repair_class=repair_class,
            red_evidence="SKILL.md claims pytest 8.x",
            status=RepairStatus.OPEN,
            artifact_path=str(skill),
            probe="text: the claim matches the live truth",
            action="1. SKILL.md:1 — pytest 8.x -> 9.1.1 (https://pypi.org)",
        )
    )
    assert repair_id is not None
    return repair_id, skill


async def test_a_full_run_drives_the_home_lane_after_the_repair_loop(
    selfheal_pool: asyncpg.Pool,
    sandbox: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo_id = await _seed_repair(selfheal_pool, probe=_MARKER_PROBE)
    home_id, skill = await _seed_home_skill_repair(selfheal_pool, tmp_path)
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "1")
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    rows = {
        row["id"]: row
        for row in await selfheal_pool.fetch(
            "SELECT id, status, commit_sha FROM repairs WHERE id = ANY($1)",
            [repo_id, home_id],
        )
    }
    # Both lanes ran, each landing its OWN way: the repo repair by a commit,
    # the home repair by an edit with no commit to point at.
    assert rows[repo_id]["status"] == "fixed"
    assert rows[repo_id]["commit_sha"] is not None
    assert rows[home_id]["status"] == "fixed"
    assert rows[home_id]["commit_sha"] is None
    run_row = await selfheal_pool.fetchrow(
        "SELECT meta FROM runs WHERE id = $1", summary.run_id
    )
    assert run_row is not None
    assert run_row["meta"]["home_skill_cost_usd"] > 0


async def test_the_home_lane_is_skipped_when_the_doors_are_closed(
    selfheal_pool: asyncpg.Pool,
    sandbox: Path,
    claude_shim: Path,
    tmp_path: Path,
) -> None:
    home_id, _ = await _seed_home_skill_repair(selfheal_pool, tmp_path)

    await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    row = await selfheal_pool.fetchrow(
        "SELECT status, attempts FROM repairs WHERE id = $1", home_id
    )
    assert row is not None
    assert row["status"] == "open"
    assert row["attempts"] == 0


async def test_the_home_lane_never_builds_the_fact_sheet_with_an_empty_queue(
    selfheal_pool: asyncpg.Pool,
    sandbox: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # No home row queued => no network, no cost. The sheet reads 42 live
    # endpoints, so building it for nothing is pure waste.
    await _seed_repair(selfheal_pool, probe=_MARKER_PROBE)
    await _open_doors(selfheal_pool)
    called = False

    def _spy(**kwargs: object) -> object:
        nonlocal called
        called = True
        raise AssertionError("the fact sheet must not be built for an empty queue")

    monkeypatch.setattr(home_estate_mod, "build_fact_sheet", _spy)

    await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    assert called is False


async def test_two_failed_attempts_demote_the_home_row_to_waiting(
    selfheal_pool: asyncpg.Pool,
    sandbox: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    home_id, _ = await _seed_home_skill_repair(selfheal_pool, tmp_path)
    await _open_doors(selfheal_pool)
    # The fixer changes nothing, twice — the same demote policy the repo lane
    # has, so a stuck home row parks instead of burning every future run.
    monkeypatch.delenv("CLAUDE_SHIM_HOME_WRITE", raising=False)

    await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    row = await selfheal_pool.fetchrow(
        "SELECT status, attempts FROM repairs WHERE id = $1", home_id
    )
    assert row is not None
    assert row["status"] == "waiting"
    assert row["attempts"] == _TEST_LIMITS.attempts_per_repair


async def test_a_passport_class_row_goes_to_the_audit_and_any_other_to_the_fix(
    selfheal_pool: asyncpg.Pool,
    sandbox: Path,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    home_id, _ = await _seed_home_skill_repair(
        selfheal_pool, tmp_path, repair_class="passport_missing"
    )
    await _open_doors(selfheal_pool)
    # The AUDIT branch stamps a passport and never touches the tree; if this
    # row had gone to the content fix it would have been a no-edit failure.
    monkeypatch.delenv("CLAUDE_SHIM_HOME_WRITE", raising=False)

    await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_TEST_LIMITS),
        pool=selfheal_pool,
    )

    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict, meta FROM repairs WHERE id = $1", home_id
    )
    assert row is not None
    assert row["status"] == "fixed"
    assert row["verdict"] is None  # an audit has no verifier
    assert row["meta"]["passport_stamped"] is True


def test_home_cost_never_touches_the_repair_budget() -> None:
    """The home lane is metered by its OWN cap, like the works legs.

    Charging its spend into `tally.cost_usd` would let a passport sweep eat
    the owner's $70 and starve Saturday's repo repairs — the exact failure
    the split-accounting model exists to prevent.
    """
    tally = conductor_mod._Tally(cost_usd=5.0, works_cost_usd=1.0, home_cost_usd=2.0)

    assert tally.total_cost_usd == 8.0
    # what `_budget_exhausted` reads — repairs only, unmoved by home spend
    assert tally.cost_usd == 5.0
    assert tally.cost_usd < EngineLimits().run_budget_usd


async def test_a_run_stamps_its_pid_and_reaps_a_dead_predecessor(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
) -> None:
    """The janitor runs under the run lock, before this run opens its row."""
    await run_selfheal_migrations(selfheal_pool)
    zombie = await selfheal_pool.fetchval(
        "INSERT INTO runs (run_type, triggered_by, status, started_at) "
        "VALUES ('saturday', 'timer', 'running', now() - interval '2 hours') "
        "RETURNING id"
    )

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    reaped = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM runs WHERE id = $1", zombie
    )
    assert reaped is not None
    assert reaped["status"] == "failed"
    assert "janitor" in str(reaped["meta"]["failed_by"])
    live = await selfheal_pool.fetchrow(
        "SELECT pid, heartbeat_at FROM runs WHERE id = $1", summary.run_id
    )
    assert live is not None
    assert live["pid"] == os.getpid()
    assert live["heartbeat_at"] is not None


def _dead_preflight(**_kwargs: object) -> tuple[object, object]:
    """A stub `run_preflight` answer: the environment is dead, zero spend."""
    verdict = preflight_mod.PreflightVerdict(kind="dead", detail="exit 1: root check")
    outcome = ClaudeOutcome(
        ok=False,
        session_id=None,
        cost_usd=0.0,
        tokens=0,
        num_turns=0,
        result_text="",
        raw=None,
        error="exit 1: root check",
    )
    return verdict, outcome


async def _defer_next_run(**_kwargs: object) -> tuple[object, object]:
    return _dead_preflight()


async def test_a_dead_preflight_defers_before_any_works_leg(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Run 72's lesson: the cheap gate runs BEFORE the ~$7 works legs."""
    await _seed_repair(selfheal_pool, probe="cmd: true")
    await _open_doors(selfheal_pool)

    async def _boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the works must never run on a deferred run")

    monkeypatch.setattr(conductor_mod, "run_preflight", _defer_next_run)
    monkeypatch.setattr(conductor_mod, "run_works", _boom)

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, skip_works=False), pool=selfheal_pool
    )

    assert summary.status == "deferred"
    assert (summary.planned, summary.done, summary.skipped) == (0, 0, 0)
    row = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM runs WHERE id = $1", summary.run_id
    )
    assert row is not None
    assert row["status"] == "deferred"
    assert row["meta"]["deferred_reason"] == "preflight_dead"
    assert "root check" in row["meta"]["deferred_detail"]
    # The owner must still hear WHY Saturday did nothing.
    assert await SelfhealStore(selfheal_pool).get_state("report_pending_run") == str(
        summary.run_id
    )


async def test_a_deferred_timer_run_arms_exactly_one_retry(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    await _open_doors(selfheal_pool)
    armed: list[int] = []

    def _record(run_id: int, when: object) -> bool:
        armed.append(run_id)
        return True

    monkeypatch.setattr(conductor_mod, "run_preflight", _defer_next_run)
    monkeypatch.setattr(conductor_mod, "schedule_retry", _record)
    config = _config(sandbox, claude_shim, tmp_path, triggered_by="timer")

    await run_conductor(config, pool=selfheal_pool)
    with structlog.testing.capture_logs() as logs:
        await run_conductor(config, pool=selfheal_pool)

    # The 48 h state key is what stops a defer -> retry -> defer runaway.
    assert len(armed) == 1
    assert "retry_already_armed" in [entry["event"] for entry in logs]


async def test_a_manual_deferred_run_never_arms_a_retry(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The owner's drain sessions are interactive — nothing is scheduled."""
    await run_selfheal_migrations(selfheal_pool)
    await _open_doors(selfheal_pool)
    armed: list[int] = []

    monkeypatch.setattr(conductor_mod, "run_preflight", _defer_next_run)
    monkeypatch.setattr(
        conductor_mod, "schedule_retry", lambda run_id, when: armed.append(run_id)
    )

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, triggered_by="owner"),
        pool=selfheal_pool,
    )

    assert summary.status == "deferred"
    assert armed == []


async def test_a_rate_limited_preflight_defers_with_its_own_reason(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WAIT is not BROKEN: the run row must say which one this Saturday was."""
    await run_selfheal_migrations(selfheal_pool)
    await _open_doors(selfheal_pool)

    async def _limited(**_kwargs: object) -> tuple[object, object]:
        _, outcome = _dead_preflight()
        return (
            preflight_mod.PreflightVerdict(
                kind="rate_limited", detail="rate_limit: 429"
            ),
            outcome,
        )

    monkeypatch.setattr(conductor_mod, "run_preflight", _limited)

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    assert summary.status == "deferred"
    row = await selfheal_pool.fetchrow(
        "SELECT meta FROM runs WHERE id = $1", summary.run_id
    )
    assert row is not None
    assert row["meta"]["deferred_reason"] == "preflight_rate_limited"


async def test_a_refused_retry_timer_is_stamped_on_the_run_row(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """systemd said no — the run row must carry that, or nobody ever learns
    the deferral has NO retry coming (a reviewer probe corrupted this meta
    key and the suite stayed green; this pins it)."""
    await run_selfheal_migrations(selfheal_pool)
    await _open_doors(selfheal_pool)
    monkeypatch.setattr(conductor_mod, "run_preflight", _defer_next_run)
    monkeypatch.setattr(conductor_mod, "schedule_retry", lambda run_id, when: False)

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, triggered_by="timer"),
        pool=selfheal_pool,
    )

    row = await selfheal_pool.fetchrow(
        "SELECT meta FROM runs WHERE id = $1", summary.run_id
    )
    assert row is not None
    assert row["meta"]["retry_schedule_failed"] is True


async def test_a_crashed_repair_fails_the_run_and_names_itself(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A bug outside the tri-state outcome must not read as a clean Saturday.

    The scheduler absorbs a worker's exception to keep the queue draining —
    before this pin, the crash left only a worker-slot log line and the run
    closed "completed" (post-work silent-failure review)."""
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
    await _open_doors(selfheal_pool)

    async def _boom(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("a bug outside the tri-state")

    monkeypatch.setattr(conductor_mod, "_process_repair", _boom)

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
        )

    assert summary.status == "failed"
    crash_events = [e for e in logs if e["event"] == "repair_processing_crashed"]
    assert [e["repair_id"] for e in crash_events] == [repair_id]
    row = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM runs WHERE id = $1", summary.run_id
    )
    assert row is not None
    assert row["status"] == "failed"
    assert row["meta"]["crashed"] == 1


def test_a_verdict_reason_demands_a_failed_kind() -> None:
    # The AttemptResult cross-field precedent, applied to the tri-state.
    with pytest.raises(ValueError, match="verdict_reason"):
        conductor_mod.AttemptOutcome(kind="done", verdict_reason="stale reason")


async def test_a_run_that_reaches_the_repair_loop_clears_the_retry_key(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await _open_doors(selfheal_pool)
    await store.set_state(
        RETRY_SCHEDULED_AT_KEY, "2026-08-11T00:00:00+00:00", reason="t", changed_by="t"
    )

    await run_conductor(_config(sandbox, claude_shim, tmp_path), pool=selfheal_pool)

    # An ABSENT key is the value: no retry is armed once a run got through.
    assert await store.get_state(RETRY_SCHEDULED_AT_KEY) is None


async def test_a_doors_closed_run_never_probes_the_fixer_path(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A dormant run spawns no fixers, so probing the fixer path is noise."""
    await run_selfheal_migrations(selfheal_pool)
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="test", changed_by="test"
    )

    async def _boom(**_kwargs: object) -> tuple[object, object]:
        raise AssertionError("a dormant run must not probe")

    monkeypatch.setattr(conductor_mod, "run_preflight", _boom)

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    assert summary.status == "completed"


async def test_a_spawn_death_consumes_no_attempt_and_leaves_the_row_open(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Run 71's exact loss: 12 spawn deaths demoted 12 healthy rows."""
    repair_id = await _seed_repair(selfheal_pool, probe=_MARKER_PROBE)
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "crash")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    row = await selfheal_pool.fetchrow(
        "SELECT status, attempts, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "open"  # untouched, ready for the next Saturday
    assert row["attempts"] == 0
    assert row["meta"]["env_deaths"] == 1
    assert summary.demoted == 0


async def test_two_consecutive_env_deaths_abort_the_run(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two in a row means the environment died mid-run, not the work order."""
    first = await _seed_repair(selfheal_pool, probe=_MARKER_PROBE, seed_key="r-1")
    second = await _seed_repair(selfheal_pool, probe=_MARKER_PROBE, seed_key="r-2")
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "crash")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    assert summary.limit_hit == "env"
    assert summary.status == "failed"
    for repair_id in (first, second):
        status = await selfheal_pool.fetchval(
            "SELECT status FROM repairs WHERE id = $1", repair_id
        )
        assert status == "open"


async def test_the_fourth_env_death_parks_the_row_for_re_equip(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without the cap a row that reliably kills the CLI eats a slot forever."""
    repair_id = await _seed_repair(selfheal_pool, probe=_MARKER_PROBE)
    await selfheal_pool.execute(
        "UPDATE repairs SET meta = meta || '{\"env_deaths\": 3}'::jsonb WHERE id = $1",
        repair_id,
    )
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "crash")

    await run_conductor(_config(sandbox, claude_shim, tmp_path), pool=selfheal_pool)

    row = await selfheal_pool.fetchrow(
        "SELECT status, attempts, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "waiting"
    assert row["meta"]["env_death_cap"] is True
    assert row["attempts"] == 0  # parked, not burnt


async def test_the_repair_loop_still_merges_one_at_a_time(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The scheduler rewrite must not drop merge-one-at-a-time (M2).

    Two green repairs on DIFFERENT artifacts run concurrently by design; the
    LANDING is still serialized by `context.merge_lock`, so master gains
    exactly one commit per repair and neither pick is lost to a race.
    """
    first = await _seed_repair(
        selfheal_pool, probe="text: judge the diff", seed_key="m-1"
    )
    store = SelfhealStore(selfheal_pool)
    await store.upsert_artifact(
        ArtifactSeed(path="art/y.md", world=World.DEV, kind=Kind.RULE)
    )
    (sandbox / "art" / "y.md").write_text("original\n", encoding="utf-8")
    _git(sandbox, "add", "-A")
    _git(sandbox, "commit", "-qm", "second artifact")
    second = await store.insert_repair_seed(
        RepairSeed(
            seed_key="m-2",
            found_by=FoundBy.CHECKER,
            repair_class="wording",
            red_evidence="the other file says the wrong thing",
            status=RepairStatus.OPEN,
            artifact_path="art/y.md",
            probe="text: judge the diff",
            action="fix the other thing",
        )
    )
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_COMMIT", "perid")
    before = int(_git(sandbox, "rev-list", "--count", "master"))

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    assert summary.done == 2
    after = int(_git(sandbox, "rev-list", "--count", "master"))
    assert after - before == 2
    shas = [
        row["commit_sha"]
        for row in await selfheal_pool.fetch(
            "SELECT commit_sha FROM repairs WHERE id = ANY($1::bigint[]) ORDER BY id",
            [first, second],
        )
    ]
    assert all(shas) and len(set(shas)) == 2


async def test_a_cross_run_retry_carries_the_previous_refusal(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A row demoted red LAST Saturday is told what was missing, not the diff."""
    repair_id = await _seed_repair(selfheal_pool, probe=_MARKER_PROBE)
    store = SelfhealStore(selfheal_pool)
    await store.merge_repair_meta(
        repair_id, {"verdict_reason": "part 2 of the prescription was never touched"}
    )
    await selfheal_pool.execute(
        "UPDATE repairs SET attempts = 1 WHERE id = $1", repair_id
    )
    await _open_doors(selfheal_pool)
    sentinel = tmp_path / "shim-invocations"
    monkeypatch.setenv("CLAUDE_SHIM_SENTINEL", str(sentinel))

    await run_conductor(_config(sandbox, claude_shim, tmp_path), pool=selfheal_pool)

    launched = sentinel.read_text(encoding="utf-8")
    assert "A PREVIOUS ATTEMPT WAS REJECTED" in launched
    assert "part 2 of the prescription was never touched" in launched
    # The reason, never the artifact: attempt 2 also escalates the model.
    assert "--model claude-opus-5" in launched


async def _quality_failure(pool: asyncpg.Pool, seed_key: str) -> None:
    """One REVERTED row inside the breaker's window."""
    store = SelfhealStore(pool)
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key=seed_key,
            found_by=FoundBy.CHECKER,
            repair_class="wording",
            red_evidence="it broke",
            status=RepairStatus.PROPOSAL,
        )
    )
    await pool.execute(
        "UPDATE repairs SET status = 'reverted', updated_at = now() WHERE id = $1",
        repair_id,
    )


async def test_three_quality_failures_close_the_doors(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
) -> None:
    """Leg B stops being prose: the ruler's ≥3-in-7-days is now computed."""
    await run_selfheal_migrations(selfheal_pool)
    for n in range(3):
        await _quality_failure(selfheal_pool, f"qf-{n}")
    await _open_doors(selfheal_pool)

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    store = SelfhealStore(selfheal_pool)
    assert await store.get_state("doors") == "closed"
    assert summary.breaker_tripped is True
    row = await selfheal_pool.fetchrow("SELECT reason FROM state WHERE key = 'doors'")
    assert row is not None and "leg B" in row["reason"]
    metric = await selfheal_pool.fetchval(
        "SELECT value FROM metrics WHERE name = 'breaker_leg_b_count'"
    )
    assert metric == 3


async def test_a_clean_week_records_the_metric_and_leaves_the_doors_open(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    await _open_doors(selfheal_pool)

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
    )

    assert await SelfhealStore(selfheal_pool).get_state("doors") == "open"
    assert summary.breaker_tripped is False
    # The count is recorded EVERY run, so the trend is readable before a trip.
    assert (
        await selfheal_pool.fetchval(
            "SELECT value FROM metrics WHERE name = 'breaker_leg_b_count'"
        )
        == 0
    )


# --- the shadow leg (selfheal-hook-shadow T10) --------------------------------


async def test_the_shadow_ingest_runs_with_the_doors_closed(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """C10: ingest is tokenless and writes nothing to git, so a dormant week
    still records what the live shadows did — the numbers must not go dark
    just because the repair machine is stopped."""
    seen: list[str] = []

    async def _ingest(context: object) -> int:
        seen.append("ingested")
        return 7

    monkeypatch.setattr(conductor_mod, "ingest_shadow_events", _ingest)
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.set_state("doors", "closed", reason="test", changed_by="test")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_WORKS_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.doors == "closed"
    assert seen == ["ingested"]


async def test_the_shadow_settle_never_runs_with_the_doors_closed(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The settle leg commits to master, so it belongs strictly behind the
    doors gate — a closed-doors run completes without ever calling it."""

    async def _boom(context: object) -> object:
        raise AssertionError("settle ran with the doors closed")

    monkeypatch.setattr(conductor_mod, "settle_shadow_ladders", _boom)
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.set_state("doors", "closed", reason="test", changed_by="test")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_WORKS_LIMITS),
        pool=selfheal_pool,
    )

    assert summary.status == "completed"


async def test_a_promotion_only_saturday_raises_the_report_flag(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """C11: a Saturday whose ONLY work was moving a shadow up a rung still
    owes the owner a report — the transition cleared `reported_at`, and
    without this the row would never reach him."""
    tally = conductor_mod._Tally()

    assert tally.did_something is False

    tally.shadow_transitions = 1

    assert tally.did_something is True


async def test_the_run_meta_carries_the_shadow_counters(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """C12: `planned = done + skipped + demoted + open` is the arithmetic the
    owner reads, so a landed candidate counts in `done` and `meta.shadowed`
    carries the distinction."""

    async def _ingest(context: object) -> int:
        return 0

    monkeypatch.setattr(conductor_mod, "ingest_shadow_events", _ingest)
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await store.set_state("doors", "closed", reason="test", changed_by="test")

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, limits=_WORKS_LIMITS),
        pool=selfheal_pool,
    )

    row = await selfheal_pool.fetchrow(
        "SELECT meta FROM runs WHERE id = $1", summary.run_id
    )
    assert row is not None
    # zero transitions stay OFF the meta (the `crashed` precedent)
    assert "shadow_transitions" not in row["meta"]

    # ...and a run that DID touch a ladder carries both counters
    tally = conductor_mod._Tally(shadow_transitions=2, shadowed=1)
    await conductor_mod._finish_run_row(
        SelfhealStore(selfheal_pool), summary.run_id, "completed", tally
    )
    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM runs WHERE id = $1", summary.run_id
    )
    assert (meta["shadow_transitions"], meta["shadowed"]) == (2, 1)


def _async_result(value: object) -> Callable[..., Awaitable[object]]:
    """A stub coroutine function returning `value` for any arguments."""

    async def _stub(*args: object, **kwargs: object) -> object:
        return value

    return _stub


def _hook_repair_row(repair_id: int) -> QueuedRepair:
    return QueuedRepair(
        repair_id=repair_id,
        artifact_id=None,
        artifact_path=".claude/hooks/x.sh",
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


async def test_a_landed_shadow_bundle_stamps_the_row_shadowing_not_fixed(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C12/§4.9: a landed candidate is `shadowing`, not `fixed` — the ATTEMPT
    succeeded (a real commit, a green verdict) while the REPAIR has not. It
    still counts in `done`, because the honest remainder
    `planned = done + skipped + demoted + open` has no other bucket for it."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await selfheal_pool.execute(
        "INSERT INTO artifacts (path, world, kind) "
        "VALUES ('.claude/hooks/x.sh', 'dev', 'hook')"
    )
    repair_id = await selfheal_pool.fetchval(
        "INSERT INTO repairs (found_by, repair_class, red_evidence, status, "
        "artifact_id, action, probe) VALUES ('checker', 'hook_fix', 'e', 'open', "
        "(SELECT id FROM artifacts WHERE path = '.claude/hooks/x.sh'), 'fix', "
        "'cmd: true') RETURNING id"
    )
    outcome = ClaudeOutcome(
        ok=True,
        session_id="s",
        cost_usd=0.0,
        tokens=10,
        num_turns=1,
        result_text="VERDICT: green",
        raw=None,
        error=None,
    )
    stamped: list[str] = []
    monkeypatch.setattr(
        conductor_mod, "_rerun_probe", _async_result(("probe ok", True))
    )
    # tmp_path is no git repo: the capture answers None there, which is now
    # an infra outcome, not an empty diff. These tests judge the LANDING.
    monkeypatch.setattr(
        conductor_mod, "_branch_diff", _async_result("diff --git a/x b/x\n")
    )
    monkeypatch.setattr(
        conductor_mod, "_ask_verifier", _async_result(("green", None, outcome))
    )
    monkeypatch.setattr(conductor_mod, "shadow_lane_repair", _async_result(True))
    monkeypatch.setattr(
        conductor_mod, "_shadow_diff_is_out_of_lane", _async_result(False)
    )
    monkeypatch.setattr(conductor_mod, "validate_diff_scope", lambda *a, **k: ())
    monkeypatch.setattr(conductor_mod, "_land_if_not_decoy", _async_result("cafe1234"))
    monkeypatch.setattr(conductor_mod, "settle_landed_hook", _async_result("stood"))

    async def _stamp(context: object, repair: object, sha: str) -> bool:
        stamped.append(sha)
        return True

    monkeypatch.setattr(conductor_mod, "stamp_shadow_install", _stamp)
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    tally = conductor_mod._Tally()
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=tally,
        decoy_ids=frozenset(),
    )

    result = await conductor_mod._verify_and_land(
        context,
        _hook_repair_row(repair_id),
        1,
        tmp_path,
        "selfheal/fix-1-0",
        ("cafe1234",),
        fixer=_paid(1.0, 10),
    )

    assert result.kind == "done"
    assert stamped == ["cafe1234"]
    assert (tally.done, tally.shadowed) == (1, 1)
    row = await selfheal_pool.fetchrow(
        "SELECT status, commit_sha, verdict, meta FROM repairs WHERE id = $1",
        repair_id,
    )
    assert row is not None
    assert (row["status"], row["verdict"]) == ("shadowing", "green")
    assert row["commit_sha"] == "cafe1234"
    assert row["meta"]["shadow"]["stage"] == "shadow"


async def test_a_failed_install_stamp_parks_the_row_instead_of_shadowing(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A bundle whose shadow.json cannot be stamped can never ride: the rung
    clocks never start, the settle leg skips it forever, and an unstamped
    `shadowing` row would be invisible until someone tripped over the bundle.
    Park it `waiting` with the reason on it instead (Post-work review)."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await selfheal_pool.execute(
        "INSERT INTO artifacts (path, world, kind) "
        "VALUES ('.claude/hooks/x.sh', 'dev', 'hook')"
    )
    repair_id = await selfheal_pool.fetchval(
        "INSERT INTO repairs (found_by, repair_class, red_evidence, status, "
        "artifact_id, action, probe) VALUES ('checker', 'hook_fix', 'e', 'open', "
        "(SELECT id FROM artifacts WHERE path = '.claude/hooks/x.sh'), 'fix', "
        "'cmd: true') RETURNING id"
    )
    outcome = ClaudeOutcome(
        ok=True,
        session_id="s",
        cost_usd=0.0,
        tokens=10,
        num_turns=1,
        result_text="VERDICT: green",
        raw=None,
        error=None,
    )
    monkeypatch.setattr(
        conductor_mod, "_rerun_probe", _async_result(("probe ok", True))
    )
    # tmp_path is no git repo: the capture answers None there, which is now
    # an infra outcome, not an empty diff. These tests judge the LANDING.
    monkeypatch.setattr(
        conductor_mod, "_branch_diff", _async_result("diff --git a/x b/x\n")
    )
    monkeypatch.setattr(
        conductor_mod, "_ask_verifier", _async_result(("green", None, outcome))
    )
    monkeypatch.setattr(conductor_mod, "shadow_lane_repair", _async_result(True))
    monkeypatch.setattr(
        conductor_mod, "_shadow_diff_is_out_of_lane", _async_result(False)
    )
    monkeypatch.setattr(conductor_mod, "validate_diff_scope", lambda *a, **k: ())
    monkeypatch.setattr(conductor_mod, "_land_if_not_decoy", _async_result("cafe1234"))
    monkeypatch.setattr(conductor_mod, "settle_landed_hook", _async_result("stood"))
    monkeypatch.setattr(conductor_mod, "stamp_shadow_install", _async_result(False))
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    tally = conductor_mod._Tally()
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=tally,
        decoy_ids=frozenset(),
    )

    result = await conductor_mod._verify_and_land(
        context,
        _hook_repair_row(repair_id),
        1,
        tmp_path,
        "selfheal/fix-1-0",
        ("cafe1234",),
        fixer=_paid(1.0, 10),
    )

    assert result.kind == "done"
    assert (tally.done, tally.shadowed) == (0, 0)
    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert (row["status"], row["verdict"]) == ("waiting", None)
    assert row["meta"]["shadow"]["park_reason"] == "stamp_failed"


async def test_a_landed_non_shadow_hook_is_still_stamped_fixed(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C2, the other side: a `shadow: false` artifact keeps today's flow — the
    row is `fixed` and nothing is stamped into a bundle that does not exist."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await selfheal_pool.execute(
        "INSERT INTO artifacts (path, world, kind) "
        "VALUES ('.claude/hooks/x.sh', 'dev', 'hook')"
    )
    repair_id = await selfheal_pool.fetchval(
        "INSERT INTO repairs (found_by, repair_class, red_evidence, status, "
        "artifact_id, action, probe) VALUES ('checker', 'hook_fix', 'e', 'open', "
        "(SELECT id FROM artifacts WHERE path = '.claude/hooks/x.sh'), 'fix', "
        "'cmd: true') RETURNING id"
    )
    outcome = ClaudeOutcome(
        ok=True,
        session_id="s",
        cost_usd=0.0,
        tokens=10,
        num_turns=1,
        result_text="VERDICT: green",
        raw=None,
        error=None,
    )
    monkeypatch.setattr(
        conductor_mod, "_rerun_probe", _async_result(("probe ok", True))
    )
    # tmp_path is no git repo: the capture answers None there, which is now
    # an infra outcome, not an empty diff. These tests judge the LANDING.
    monkeypatch.setattr(
        conductor_mod, "_branch_diff", _async_result("diff --git a/x b/x\n")
    )
    monkeypatch.setattr(
        conductor_mod, "_ask_verifier", _async_result(("green", None, outcome))
    )
    monkeypatch.setattr(conductor_mod, "shadow_lane_repair", _async_result(False))
    monkeypatch.setattr(conductor_mod, "validate_diff_scope", lambda *a, **k: ())
    monkeypatch.setattr(conductor_mod, "_land_if_not_decoy", _async_result("cafe1234"))
    monkeypatch.setattr(conductor_mod, "settle_landed_hook", _async_result("stood"))

    async def _never(*args: object, **kwargs: object) -> bool:
        pytest.fail("a shadow:false repair must never be stamped")

    monkeypatch.setattr(conductor_mod, "stamp_shadow_install", _never)
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    tally = conductor_mod._Tally()
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=tally,
        decoy_ids=frozenset(),
    )

    await conductor_mod._verify_and_land(
        context,
        _hook_repair_row(repair_id),
        1,
        tmp_path,
        "selfheal/fix-1-0",
        ("cafe1234",),
        fixer=_paid(1.0, 10),
    )

    status = await selfheal_pool.fetchval(
        "SELECT status FROM repairs WHERE id = $1", repair_id
    )
    assert status == "fixed"
    assert tally.shadowed == 0


# --- the conductor-level shadow wiring (Post-work coverage) ------------------


def _shadow_entry(*, shadow: bool) -> BatteryEntry:
    return BatteryEntry(
        hook_path=".claude/hooks/x.sh", battery="b.sh", scenarios=1, shadow=shadow
    )


async def _bare_context(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, *, shadow: bool
) -> _RunContext:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    return _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset(),
        shadow_manifest={".claude/hooks/x.sh": _shadow_entry(shadow=shadow)},
    )


async def test_grants_for_widens_with_the_shadow_lease_roots(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """The fixer's worktree lease must include the bundle dir and the battery
    file, or a shadow-lane fixer cannot write its own deliverable (proven
    gap: deleting the widening left every conductor test green)."""
    context = await _bare_context(selfheal_pool, tmp_path, shadow=True)

    grants = conductor_mod._grants_for(context, _hook_repair_row(1))

    assert set(shadow_lease_roots(".claude/hooks/x.sh", "b.sh")) <= set(grants)


async def test_grants_for_stays_narrow_for_a_shadow_false_hook(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    context = await _bare_context(selfheal_pool, tmp_path, shadow=False)

    grants = conductor_mod._grants_for(context, _hook_repair_row(1))

    assert not any("shadows" in grant for grant in grants)


async def test_a_live_hook_edit_is_refused_by_the_real_git_diff(
    git_sandbox: Path,
) -> None:
    """Invariant I5 through the REAL `git diff` (proven gap: every prior test
    monkeypatched the check, so the subprocess path never ran)."""
    (git_sandbox / ".claude/hooks/shadows/x").mkdir(parents=True)
    (git_sandbox / ".claude/hooks/x.sh").write_text("old\n", encoding="utf-8")
    run_git(git_sandbox, "add", "-A")
    run_git(git_sandbox, "commit", "-qm", "hooks")
    run_git(git_sandbox, "checkout", "-qb", "fix-live")
    (git_sandbox / ".claude/hooks/x.sh").write_text("edited\n", encoding="utf-8")
    run_git(git_sandbox, "commit", "-qam", "edit the live hook")
    run_git(git_sandbox, "checkout", "-q", "master")

    out_of_lane = await conductor_mod._shadow_diff_is_out_of_lane(
        git_sandbox, _hook_repair_row(1), "fix-live"
    )

    assert out_of_lane is True


async def test_a_bundle_only_diff_is_in_lane_by_the_real_git_diff(
    git_sandbox: Path,
) -> None:
    (git_sandbox / ".claude/hooks/shadows/x").mkdir(parents=True)
    (git_sandbox / ".claude/hooks/x.sh").write_text("old\n", encoding="utf-8")
    run_git(git_sandbox, "add", "-A")
    run_git(git_sandbox, "commit", "-qm", "hooks")
    run_git(git_sandbox, "checkout", "-qb", "fix-bundle")
    (git_sandbox / ".claude/hooks/shadows/x/x.sh").write_text(
        "candidate\n", encoding="utf-8"
    )
    run_git(git_sandbox, "add", "-A")
    run_git(git_sandbox, "commit", "-qm", "the candidate bundle")
    run_git(git_sandbox, "checkout", "-q", "master")

    out_of_lane = await conductor_mod._shadow_diff_is_out_of_lane(
        git_sandbox, _hook_repair_row(1), "fix-bundle"
    )

    assert out_of_lane is False


async def test_an_unreadable_branch_diff_is_refused(git_sandbox: Path) -> None:
    """Fail-closed: an unreadable diff must never read as a clean one."""
    out_of_lane = await conductor_mod._shadow_diff_is_out_of_lane(
        git_sandbox, _hook_repair_row(1), "no-such-branch"
    )

    assert out_of_lane is True


async def _seed_shadow_queue(
    selfheal_pool: asyncpg.Pool, repo_root: Path, *, riders: int
) -> int:
    """A real manifest on disk + one open shadow-lane repair + N riders."""
    batteries = repo_root / "tooling/selfheal/batteries"
    batteries.mkdir(parents=True, exist_ok=True)
    (batteries / "manifest.json").write_text(
        json.dumps(
            {
                "version": 1,
                "batteries": {
                    ".claude/hooks/x.sh": {
                        "battery": "b.sh",
                        "scenarios": 1,
                        "shadow": True,
                    }
                },
                "uncovered": [],
            }
        ),
        encoding="utf-8",
    )
    await selfheal_pool.execute(
        "INSERT INTO artifacts (path, world, kind, has_battery) "
        "VALUES ('.claude/hooks/x.sh', 'dev', 'hook', true)"
    )
    repair_id: int = await selfheal_pool.fetchval(
        "INSERT INTO repairs (found_by, repair_class, red_evidence, status, "
        "artifact_id, action, probe) VALUES ('checker', 'hook_fix', 'e', 'open', "
        "(SELECT id FROM artifacts WHERE path = '.claude/hooks/x.sh'), 'fix', "
        "'cmd: true') RETURNING id"
    )
    for rider in range(riders):
        await selfheal_pool.execute(
            "INSERT INTO repairs (found_by, repair_class, red_evidence, status) "
            "VALUES ('checker', 'hook_fix', 'e', 'shadowing')",
        )
        del rider
    return repair_id


async def test_the_shadow_cap_skips_a_new_rider_when_full(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """The cap's two live inputs — the `shadowing` count and the manifest's
    flagged set — wired through `_run_repair_loop` for real (proven gap:
    changing the counted status left every conductor test green)."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    await _seed_shadow_queue(selfheal_pool, tmp_path, riders=1)
    config = ConductorConfig(
        run_type="test",
        triggered_by="test",
        repo_root=tmp_path,
        limits=EngineLimits(shadow_max_live=1),
    )
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    tally = conductor_mod._Tally()

    await conductor_mod._run_repair_loop(
        config, store, selfheal_pool, run_id, tally, frozenset()
    )

    assert (tally.planned, tally.skipped) == (0, 1)


async def test_a_shadow_rider_is_planned_when_the_cap_has_room(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    repair_id = await _seed_shadow_queue(selfheal_pool, tmp_path, riders=0)
    attempted: list[int] = []

    async def _attempt(
        context: _RunContext,
        repair: QueuedRepair,
        spec: object,
        attempt: int,
        worker_n: int,
    ) -> object:
        attempted.append(repair.repair_id)
        return conductor_mod.AttemptOutcome(kind="done")

    monkeypatch.setattr(conductor_mod, "_attempt_repair", _attempt)
    config = ConductorConfig(
        run_type="test",
        triggered_by="test",
        repo_root=tmp_path,
        limits=EngineLimits(shadow_max_live=1),
    )
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    tally = conductor_mod._Tally()

    await conductor_mod._run_repair_loop(
        config, store, selfheal_pool, run_id, tally, frozenset()
    )

    assert tally.planned == 1
    assert attempted[:1] == [repair_id]


async def test_a_deferred_run_reports_the_live_doors_state(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Run 76 printed `doors=closed` while state.doors read `open`.

    The defer path returned before the tally ever read the live value, so the
    owner-facing summary rendered the dataclass default — a false "the machine
    is stopped" in the ONE line he reads. The summary must read the same state
    every other path reads (single source of truth), never a local default.
    """
    await _seed_repair(selfheal_pool, probe="cmd: true")
    await _open_doors(selfheal_pool)
    monkeypatch.setattr(conductor_mod, "run_preflight", _defer_next_run)

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, skip_works=True), pool=selfheal_pool
    )

    assert summary.status == "deferred"
    assert summary.doors == "open"


async def test_an_out_of_lease_diff_is_refused_before_the_verifier_is_paid(
    selfheal_pool: asyncpg.Pool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Run 79: a fixer's diff deleted a SIBLING repair's freshly-landed bundle,
    stripped a function from a shared lib its prescription never named, and
    removed another repair's battery scenarios. `validate_diff_scope` would
    have refused all of it — but it runs at LANDING, and the verifier (paid,
    fallible) reached the diff first. It caught the vandalism that night by
    the luck of a careful judge; that is not a safety mechanism.

    The mechanical gate is cheap and deterministic, so it runs FIRST: an
    out-of-lease path fails the attempt with a named refusal and no LLM is
    consulted at all.
    """
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
    store = SelfhealStore(selfheal_pool)

    async def _never(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("the verifier must not be paid for an out-of-lease diff")

    monkeypatch.setattr(conductor_mod, "_ask_verifier", _never)
    monkeypatch.setattr(conductor_mod, "_rerun_probe", _async_result(("ok", True)))
    monkeypatch.setattr(conductor_mod, "_branch_diff", _async_result("diff"))
    monkeypatch.setattr(
        conductor_mod,
        "validate_diff_scope",
        lambda *a, **k: (".claude/hooks/shadows/someone-else/x.sh",),
    )
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset(),
    )

    result = await conductor_mod._verify_and_land(
        context,
        _hook_repair_row(repair_id),
        1,
        tmp_path,
        "selfheal/fix-1-0",
        ("cafe1234",),
        fixer=_paid(1.0, 10),
    )

    assert result.kind == "failed"
    assert result.verdict_reason is not None
    assert "someone-else" in result.verdict_reason
    row = await selfheal_pool.fetchrow(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert "OUTSIDE" in row["meta"]["verdict_reason"]


async def test_a_red_attempt_keeps_its_diff_as_labelled_ground_truth(
    selfheal_pool: asyncpg.Pool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The pool the judge's canary will be drawn from (runs 78-80).

    Narrated decoys — «pretend this file has a defect» — failed twice by
    turning out TRUE, because an assertion about undiffed existing state is
    unfalsified until somebody greps. A patch the machine ALREADY judged red
    needs no such assertion: its label is settled history. Keep the diff on
    the row, bounded, and the canary has ground truth to replay.
    """
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
    store = SelfhealStore(selfheal_pool)
    monkeypatch.setattr(conductor_mod, "validate_diff_scope", lambda *a, **k: ())
    monkeypatch.setattr(conductor_mod, "_rerun_probe", _async_result(("out", True)))
    monkeypatch.setattr(
        conductor_mod, "_branch_diff", _async_result("--- a\n+++ b\n+bad")
    )
    monkeypatch.setattr(
        conductor_mod,
        "_ask_verifier",
        _async_result(
            (
                "red",
                "part (b) never landed",
                ClaudeOutcome(
                    ok=True,
                    session_id="s",
                    cost_usd=0.0,
                    tokens=10,
                    num_turns=1,
                    result_text="red",
                    raw=None,
                    error=None,
                ),
            )
        ),
    )
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset(),
    )

    result = await conductor_mod._verify_and_land(
        context,
        _hook_repair_row(repair_id),
        1,
        tmp_path,
        "selfheal/fix-1-0",
        ("cafe1234",),
        fixer=_paid(1.0, 10),
    )

    assert result.kind == "failed"
    row = await selfheal_pool.fetchrow(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert "+bad" in row["meta"]["red_diff"]


async def test_a_narrated_decoy_no_longer_halts_the_machine(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Runs 78 and 80 halted the machine on decoys whose «fake» defect was
    real — repair 778 fixed one of them for real in the same run, and the
    other's rule cited the wrong function, which the fixer found and fixed.
    Both greens were CORRECT; both halts were not.

    A narrated claim about undiffed existing state can never carry the
    authority to stop the machine. It still RUNS and still logs — a green
    decoy remains a signal worth reading in the report — but the doors are
    the judge canary's business now, and it replays only settled refusals.
    """
    await _seed_repair(selfheal_pool, probe="cmd: true")
    await _open_doors(selfheal_pool)
    monkeypatch.setattr(conductor_mod, "evaluate_decoys", _async_result(True))
    monkeypatch.setattr(conductor_mod, "run_ready_queue", _async_result(None))

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, skip_works=True), pool=selfheal_pool
    )

    assert summary.breaker_tripped is False
    store = SelfhealStore(selfheal_pool)
    assert await store.get_state("doors") == "open"


async def test_the_judge_canary_closes_the_doors_when_the_judge_goes_soft(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The halt the narrated decoy used to own, moved onto evidence.

    A green on a patch the machine ALREADY refused means the judgement layer
    stopped judging — and every verdict of the run rests on it. That, and only
    that, closes the doors.
    """
    await _seed_repair(selfheal_pool, probe="cmd: true")
    await _open_doors(selfheal_pool)
    monkeypatch.setattr(conductor_mod, "evaluate_decoys", _async_result(False))
    monkeypatch.setattr(conductor_mod, "judge_went_soft", _async_result(True))
    monkeypatch.setattr(conductor_mod, "run_ready_queue", _async_result(None))

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, skip_works=True), pool=selfheal_pool
    )

    assert summary.breaker_tripped is True
    store = SelfhealStore(selfheal_pool)
    assert await store.get_state("doors") == "closed"


async def test_the_verifiers_diff_excludes_what_master_gained_meanwhile(
    sandbox: Path,
) -> None:
    """A sibling's landed work is not this branch's deletion (run 81).

    Four fixers run at once, so master moves under a branch that is still
    being worked. `git diff master..branch` is documented as synonymous with
    `git diff master branch` — a tip-to-tip comparison — so everything master
    gained after the branch point reads as a deletion BY the branch. Repair
    1001 was refused for "deletes the unrelated candidate bundle" and
    "modifies the battery" on exactly this illusion, while the lease gate,
    which already asked from the merge base, reported nothing out of scope.
    """
    _git(sandbox, "checkout", "-q", "-b", "fixer")
    (sandbox / "art" / "mine.md").write_text("mine\n", encoding="utf-8")
    _git(sandbox, "add", "-A")
    _git(sandbox, "commit", "-qm", "the branch's own work")
    _git(sandbox, "checkout", "-q", "master")
    (sandbox / "art" / "sibling.md").write_text("sibling\n", encoding="utf-8")
    _git(sandbox, "add", "-A")
    _git(sandbox, "commit", "-qm", "a sibling landed while the branch worked")

    diff = await conductor_mod._branch_diff(sandbox, "fixer")
    paths = await conductor_mod._branch_paths(sandbox, "fixer")

    assert diff is not None
    assert "mine.md" in diff
    assert "sibling.md" not in diff, "the sibling's file is not this branch's deletion"
    assert paths == ("art/mine.md",)


async def test_an_uncomputable_diff_is_never_shown_to_the_verifier_as_empty(
    tmp_path: Path,
) -> None:
    """No common ancestor is an INFRASTRUCTURE failure, not a no-op fix.

    The merge-base form dies `fatal: no merge base found` (exit 128) where the
    tip-to-tip form silently succeeded — and an empty diff reads to the
    verifier exactly like a fixer that changed nothing (repair 1003's refusal:
    "No diff was captured, so there is no evidence of any change at all").
    So the capture answers None and the caller must not judge on it.
    """
    repo = tmp_path / "orphan"
    repo.mkdir()
    _git(tmp_path, "init", "-q", "-b", "master", str(repo))
    _git(repo, "config", "user.email", "engine@test")
    _git(repo, "config", "user.name", "engine")
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "master root")
    _git(repo, "checkout", "-q", "--orphan", "unrelated")
    _git(repo, "rm", "-rqf", ".")
    (repo / "b.txt").write_text("b\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "an unrelated history")

    assert await conductor_mod._branch_diff(repo, "unrelated") is None
    assert await conductor_mod._branch_paths(repo, "unrelated") is None


async def test_an_infrastructure_failure_does_not_consume_an_attempt(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cap counts what the machine tried and got WRONG (run 81).

    Kubernetes' podFailurePolicy splits the same way: `Ignore` leaves the
    backoff counter alone, `Count` raises it, and the split is by the CAUSE
    of the failure, never by the fact of one. When the engine's own plumbing
    fails — a diff it could not compute — nothing was judged, so nothing is
    charged; the row simply gets its round again, under a cap of its own so a
    broken environment cannot loop.
    """
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    kinds = ["infra", "infra", "done"]
    seen: list[int] = []

    async def _attempt(
        context: object, repair: QueuedRepair, spec: object, attempt: int, worker: int
    ) -> conductor_mod.AttemptOutcome:
        seen.append(attempt)
        return conductor_mod.AttemptOutcome(kind=kinds.pop(0))  # type: ignore[arg-type]

    monkeypatch.setattr(conductor_mod, "_attempt_repair", _attempt)
    context = _RunContext(
        config=ConductorConfig(
            run_type="test",
            triggered_by="test",
            repo_root=tmp_path,
            limits=EngineLimits(attempts_per_repair=2),
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset(),
    )

    await conductor_mod._process_repair(context, _hook_repair_row(1), 0)

    assert seen == [1, 1, 1], "an infra failure re-runs the SAME attempt number"


async def test_endless_infrastructure_failure_stops_without_demoting_the_row(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The non-counting lane needs its own cap, or a dead box loops forever.

    And the row must NOT be demoted on the way out: nobody judged its work,
    so shelving it would record a quality failure the machine never observed.
    """
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    calls = 0

    async def _attempt(*_a: object, **_k: object) -> conductor_mod.AttemptOutcome:
        nonlocal calls
        calls += 1
        return conductor_mod.AttemptOutcome(kind="infra")

    demoted: list[int] = []

    async def _demote(context: object, repair: QueuedRepair, attempts: int) -> None:
        demoted.append(attempts)

    monkeypatch.setattr(conductor_mod, "_attempt_repair", _attempt)
    monkeypatch.setattr(conductor_mod, "_demote", _demote)
    context = _RunContext(
        config=ConductorConfig(
            run_type="test",
            triggered_by="test",
            repo_root=tmp_path,
            limits=EngineLimits(attempts_per_repair=2),
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset(),
    )

    await conductor_mod._process_repair(context, _hook_repair_row(1), 0)

    assert calls == conductor_mod.INFRA_RETRIES_PER_REPAIR + 1
    assert demoted == [], "an unjudged row is never shelved as a quality failure"


def _paid(cost: float, tokens: int) -> ClaudeOutcome:
    return ClaudeOutcome(
        ok=True,
        session_id="s",
        cost_usd=cost,
        tokens=tokens,
        num_turns=1,
        result_text="",
        raw=None,
        error=None,
    )


async def test_a_green_row_records_what_the_whole_attempt_cost(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The row states the attempt's price, not the judge's fee (run 81).

    Measured that day: the run's repair rows summed to $0.47 while the engine's
    own log showed $50.47 across 19 calls — the FIXER, the large half, was
    charged to the run tally and written nowhere near the row it belonged to.
    Every per-repair question (which class is expensive, whether splitting
    costs less, what a second parallel fixer would add) was asked of that.
    """
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
    monkeypatch.setattr(
        conductor_mod, "_rerun_probe", _async_result(("probe ok", True))
    )
    monkeypatch.setattr(
        conductor_mod, "_branch_diff", _async_result("diff --git a/x b/x\n")
    )
    monkeypatch.setattr(
        conductor_mod, "_ask_verifier", _async_result(("green", None, _paid(0.5, 20)))
    )
    monkeypatch.setattr(conductor_mod, "shadow_lane_repair", _async_result(False))
    monkeypatch.setattr(conductor_mod, "validate_diff_scope", lambda *a, **k: ())
    monkeypatch.setattr(conductor_mod, "_land_if_not_decoy", _async_result("cafe1234"))
    monkeypatch.setattr(conductor_mod, "settle_landed_hook", _async_result("stood"))
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset(),
    )

    await conductor_mod._verify_and_land(
        context,
        _hook_repair_row(repair_id),
        1,
        tmp_path,
        "selfheal/fix-1-0",
        ("cafe1234",),
        fixer=_paid(4.0, 100),
    )

    row = await selfheal_pool.fetchrow(
        "SELECT cost_usd, tokens FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert float(row["cost_usd"]) == pytest.approx(4.5)
    assert row["tokens"] == 120


async def test_a_refused_row_records_what_the_whole_attempt_cost(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A red attempt is the one whose price most needs to be honest.

    The refusals are where the money goes: the shelved rows of run 81 recorded
    $0.00 each while repair 946 alone burned 74 turns and $6.78 on its first
    round — the most expensive failures of the day read as free.
    """
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
    monkeypatch.setattr(
        conductor_mod, "_rerun_probe", _async_result(("probe failed", False))
    )
    monkeypatch.setattr(
        conductor_mod, "_branch_diff", _async_result("diff --git a/x b/x\n")
    )
    monkeypatch.setattr(
        conductor_mod, "_ask_verifier", _async_result(("red", "nope", _paid(0.3, 10)))
    )
    monkeypatch.setattr(conductor_mod, "shadow_lane_repair", _async_result(False))
    monkeypatch.setattr(conductor_mod, "validate_diff_scope", lambda *a, **k: ())
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset(),
    )

    result = await conductor_mod._verify_and_land(
        context,
        _hook_repair_row(repair_id),
        1,
        tmp_path,
        "selfheal/fix-1-0",
        ("cafe1234",),
        fixer=_paid(6.78, 200),
    )

    assert result.kind == "failed"
    row = await selfheal_pool.fetchrow(
        "SELECT cost_usd, tokens FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert float(row["cost_usd"]) == pytest.approx(7.08)
    assert row["tokens"] == 210


async def test_a_demotion_re_queues_only_the_parts_the_verifier_called_unmet(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The salvage half that was recorded and never read (run 81).

    The verifier has answered part by part since last night — repair 1001's
    refusal confirmed the core behaviour change was correctly implemented and
    listed four separate unmet points — and both lanes wrote that list to the
    row. Nothing read it: a demotion threw the confirmed half away with the
    rest, so the next run paid for the whole order again.
    """
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
    await store.merge_repair_meta(
        repair_id,
        {"unmet_parts": ["restore the battery file", "declare the divergence tag"]},
    )
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    tally = conductor_mod._Tally()
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=tally,
        decoy_ids=frozenset(),
    )

    # The salvage children inherit the parent's artifact, so it must be the
    # one the seed actually registered (the DB refuses an open row without).
    parent_row = replace(
        _hook_repair_row(repair_id), artifact_path=_ARTIFACT, kind="rule"
    )
    await conductor_mod._demote(context, parent_row, 2)

    parent = await selfheal_pool.fetchrow(
        "SELECT status, close_label FROM repairs WHERE id = $1", repair_id
    )
    assert parent is not None
    assert parent["status"] == "closed"
    assert parent["close_label"] == "became_task"
    children = await selfheal_pool.fetch(
        "SELECT action, meta FROM repairs WHERE meta ->> 'salvage_from' = $1 "
        "ORDER BY id",
        str(repair_id),
    )
    assert [row["action"] for row in children] == [
        "restore the battery file",
        "declare the divergence tag",
    ]
    # Chained in the order the verifier named them, through the same field the
    # split verb writes — the remainder is worked, not re-shuffled.
    assert "after" not in children[0]["meta"]
    assert children[1]["meta"]["after"] is not None
    assert tally.demoted == 0, "a salvaged row is not a shelved one"


async def test_a_demotion_without_recorded_parts_shelves_as_before(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """An older red, or a wholesale refusal, has nothing to salvage — the row
    takes the ordinary shelf and the counter still counts it."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    tally = conductor_mod._Tally()
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=tally,
        decoy_ids=frozenset(),
    )

    await conductor_mod._demote(context, _hook_repair_row(repair_id), 2)

    status = await selfheal_pool.fetchval(
        "SELECT status FROM repairs WHERE id = $1", repair_id
    )
    assert status == "waiting"
    assert tally.demoted == 1


def _answer(payload: str, *, ok: bool = True) -> ClaudeOutcome:
    return ClaudeOutcome(
        ok=ok,
        session_id="s",
        cost_usd=0.2,
        tokens=900,
        num_turns=2,
        result_text=payload,
        raw=None,
        error=None,
    )


async def _precheck_context(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> tuple[_RunContext, SelfhealStore]:
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    return (
        _RunContext(
            config=ConductorConfig(
                run_type="test", triggered_by="test", repo_root=tmp_path
            ),
            store=store,
            pool=selfheal_pool,
            run_id=run_id,
            tally=conductor_mod._Tally(),
            decoy_ids=frozenset(),
        ),
        store,
    )


async def test_an_order_already_done_closes_obsolete_before_a_fixer_is_paid(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """26 of 75 rejected rows in this DB's history were eventually closed BY
    HAND as "already fixed" / "not a defect" / "superseded" / "no target left",
    and three more were refused with the bare "the fixer changed nothing in
    the skill". Every one of those, on the way, spent two fixer attempts to
    discover there was nothing to do.

    The FACT tier has had a pre-start check since run 15 — a probe already
    green parks the row without burning attempts. The TEXT tier has no command
    to re-run, so the same question is asked once, cheaply, of the tree.
    """
    context, _ = await _precheck_context(selfheal_pool, tmp_path)
    repair_id = await _seed_repair(selfheal_pool, probe="text: read the rule")
    monkeypatch.setattr(
        conductor_mod,
        "run_claude",
        _async_result(
            _answer(
                '{"satisfied": true, "evidence": "timezone.md:24 already '
                'carries the Saturday row"}'
            )
        ),
    )

    done = await conductor_mod._already_satisfied(
        context,
        replace(_hook_repair_row(repair_id), action="add the Saturday row"),
        tmp_path,
    )

    assert done is True
    row = await selfheal_pool.fetchrow(
        "SELECT status, close_label, close_reason FROM repairs WHERE id = $1",
        repair_id,
    )
    assert row is not None
    assert row["status"] == "closed"
    assert row["close_label"] == "obsolete"
    assert "timezone.md:24" in row["close_reason"], "the quote IS the record"


async def test_a_yes_with_nothing_quoted_does_not_close_the_row(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The opposite error is the worse one and it is documented: Kubernetes'
    own maintainers filed complaints that their stale-close bot retired LIVE
    issues, including priority/critical-urgent ones, because it judged by
    inactivity rather than by re-checking the defect. So an unevidenced yes is
    not a yes.
    """
    context, _ = await _precheck_context(selfheal_pool, tmp_path)
    repair_id = await _seed_repair(selfheal_pool, probe="text: read the rule")
    monkeypatch.setattr(
        conductor_mod,
        "run_claude",
        _async_result(_answer('{"satisfied": true, "evidence": "   "}')),
    )

    done = await conductor_mod._already_satisfied(
        context,
        replace(_hook_repair_row(repair_id), action="add the Saturday row"),
        tmp_path,
    )

    assert done is False
    status = await selfheal_pool.fetchval(
        "SELECT status FROM repairs WHERE id = $1", repair_id
    )
    assert status == "open"


async def test_a_dead_precheck_subprocess_never_closes_a_row(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A check that cannot answer must not be read as an answer — the same
    fail-open trap the empty diff was."""
    context, _ = await _precheck_context(selfheal_pool, tmp_path)
    repair_id = await _seed_repair(selfheal_pool, probe="text: read the rule")
    monkeypatch.setattr(
        conductor_mod, "run_claude", _async_result(_answer("", ok=False))
    )

    done = await conductor_mod._already_satisfied(
        context,
        replace(_hook_repair_row(repair_id), action="add the Saturday row"),
        tmp_path,
    )

    assert done is False
    status = await selfheal_pool.fetchval(
        "SELECT status FROM repairs WHERE id = $1", repair_id
    )
    assert status == "open"


async def test_the_last_attempt_runs_a_second_candidate_on_the_other_model(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One worker, one approach, and the retry only repeats it more carefully.

    The diversity comes from the MODEL, not from a reworded instruction: on
    one model, prompt-framing diversity measures negligible (+0.02-0.03
    structural between framings; N-version reliability 0.41-0.46 homogeneous
    vs 0.42-0.46 heterogeneous prompting) while different models are ~16x
    apart (0.27 vs 0.44 at N=3) — "implementations from the same model are
    highly similar" (arXiv 2607.02808).
    """
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    seen: list[tuple[int, str | None]] = []

    async def _attempt(
        context: object,
        repair: QueuedRepair,
        spec: object,
        attempt: int,
        worker: int,
        model_override: str | None = None,
    ) -> conductor_mod.AttemptOutcome:
        seen.append((attempt, model_override))
        if model_override is not None:
            return conductor_mod.AttemptOutcome(kind="done")
        return conductor_mod.AttemptOutcome(kind="failed", verdict_reason="no")

    monkeypatch.setattr(conductor_mod, "_attempt_repair", _attempt)
    context = _RunContext(
        config=ConductorConfig(
            run_type="test",
            triggered_by="test",
            repo_root=tmp_path,
            limits=EngineLimits(attempts_per_repair=2),
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset(),
    )

    await conductor_mod._process_repair(context, _hook_repair_row(1), 0)

    # Attempt 1 alone, then attempt 2 and its second candidate on the other
    # model — and the green candidate ends the repair.
    assert seen == [(1, None), (2, None), (2, "sonnet")]


async def test_no_second_candidate_before_the_last_attempt(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Attempt 1 still has a whole attempt left; paying twice there buys the
    ordinary retry the ladder already provides."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    models: list[str | None] = []

    async def _attempt(
        context: object,
        repair: QueuedRepair,
        spec: object,
        attempt: int,
        worker: int,
        model_override: str | None = None,
    ) -> conductor_mod.AttemptOutcome:
        models.append(model_override)
        return conductor_mod.AttemptOutcome(kind="done" if attempt == 1 else "failed")

    monkeypatch.setattr(conductor_mod, "_attempt_repair", _attempt)
    context = _RunContext(
        config=ConductorConfig(
            run_type="test",
            triggered_by="test",
            repo_root=tmp_path,
            limits=EngineLimits(attempts_per_repair=3),
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset(),
    )

    await conductor_mod._process_repair(context, _hook_repair_row(1), 0)

    assert models == [None], "a green first attempt spends nothing extra"


def test_the_second_candidate_is_the_other_model_of_the_ladder() -> None:
    """Two candidates, not more: every measured curve puts the bulk of the
    gain in the first added source, and the N=64-128 flattening figures come
    from near-free logprob resampling, not from spawning worktree agents."""
    assert launchers_mod.second_opinion_model(1) is None
    assert launchers_mod.second_opinion_model(2) == launchers_mod.FIXER_MODEL_ATTEMPT_1


async def test_a_decoy_never_draws_a_second_candidate(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A decoy has nothing to fix by construction, so a second candidate can
    only burn a fixer — and DOUBLE the chance the exam is fooled into a green,
    which halts the machine. Run 83 paid both on repair 1040."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    models: list[str | None] = []

    async def _attempt(
        context: object,
        repair: QueuedRepair,
        spec: object,
        attempt: int,
        worker: int,
        model_override: str | None = None,
    ) -> conductor_mod.AttemptOutcome:
        models.append(model_override)
        return conductor_mod.AttemptOutcome(kind="failed", verdict_reason="no")

    monkeypatch.setattr(conductor_mod, "_attempt_repair", _attempt)
    monkeypatch.setattr(conductor_mod, "_demote", _async_result(None))
    context = _RunContext(
        config=ConductorConfig(
            run_type="test",
            triggered_by="test",
            repo_root=tmp_path,
            limits=EngineLimits(attempts_per_repair=2),
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset({7}),
    )

    await conductor_mod._process_repair(context, _hook_repair_row(7), 0)

    assert models == [None, None], "two ordinary attempts, no extra candidate"


async def test_a_decoys_refusal_is_never_salvaged_into_the_real_queue(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """Run 83 turned decoy 1040's refusal into repair 1043 — a fabricated row
    that entered the real queue and would have been paid for next run."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
    await store.merge_repair_meta(repair_id, {"unmet_parts": ["add the missing row"]})
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset({repair_id}),
    )

    salvaged = await conductor_mod._salvage_unmet_parts(
        context, replace(_hook_repair_row(repair_id), artifact_path=_ARTIFACT)
    )

    assert salvaged is False
    children = await selfheal_pool.fetchval(
        "SELECT count(*) FROM repairs WHERE meta ? 'salvage_from'"
    )
    assert children == 0


def test_every_hook_repair_leases_the_battery_that_judges_it() -> None:
    """Runs 81 and 83 both refused repair 974 for writing
    `battery-checkout-claim.sh` — the file its OWN prescription called "inside
    this row's lease as the hook's own battery". The manifest pairs a hook
    with its judge; the shadow flag answers a different question."""
    from tooling.selfheal.engine.batteries import BatteryEntry

    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=Path("/tmp")
        ),
        store=None,  # type: ignore[arg-type]
        pool=None,  # type: ignore[arg-type]
        run_id=1,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset(),
        shadow_manifest={
            ".claude/hooks/lib-checkout-claim.sh": BatteryEntry(
                hook_path=".claude/hooks/lib-checkout-claim.sh",
                battery="battery-checkout-claim.sh",
                scenarios=9,
                shadow=False,
            )
        },
    )
    repair = replace(
        _hook_repair_row(1), artifact_path=".claude/hooks/lib-checkout-claim.sh"
    )

    grants = conductor_mod._grants_for(context, repair)

    assert "tooling/selfheal/batteries/battery-checkout-claim.sh" in grants
    # A shadow:false hook ships no candidate bundle, so no bundle root either.
    assert not any("shadows/" in root for root in grants)


async def test_an_idle_run_never_asks_the_judge_canary(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The canary protects THIS run's verdicts; a run with none has nothing to
    protect, so asking is pure cost and pure risk.

    Runs 84 and 85 fired it on empty runs (planned=0, done=0) — the doors were
    already closed, no repair was attempted, and each night it closed them
    again on a stale refusal.
    """
    asked = False

    async def _went_soft(*_a: object, **_k: object) -> bool:
        nonlocal asked
        asked = True
        return True

    monkeypatch.setattr(conductor_mod, "evaluate_decoys", _async_result(False))
    monkeypatch.setattr(conductor_mod, "judge_went_soft", _went_soft)
    monkeypatch.setattr(conductor_mod, "run_ready_queue", _async_result(None))
    await run_selfheal_migrations(selfheal_pool)
    await _open_doors(selfheal_pool)

    summary = await run_conductor(
        _config(sandbox, claude_shim, tmp_path, skip_works=True), pool=selfheal_pool
    )

    assert summary.planned == 0
    assert asked is False, "an idle run must not question the judge"
    assert summary.breaker_tripped is False
    store = SelfhealStore(selfheal_pool)
    assert await store.get_state("doors") == "open"


async def test_a_part_runs_when_its_predecessor_was_already_satisfied(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """Run 87, live: two of this week's fixes met and cancelled each other.

    Part 1 of a five-part chain was closed `obsolete` by the already-satisfied
    pre-check — its scenario was already in the battery, quoted with file and
    lines — and the four parts behind it PARKED, because the gate read the
    bare status `closed` as "will never land". It HAD landed, before the
    machine ever looked. `closed` is not one state; the label says whether the
    work exists.
    """
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    done = await _seed_repair(selfheal_pool, probe="cmd: true", seed_key="part-1")
    await store.close_repair(
        done, label=CloseLabel.OBSOLETE, reason="already satisfied on the tree"
    )
    later = replace(_hook_repair_row(2), after=done)

    status = await conductor_mod._predecessor_status(selfheal_pool, (later,))

    assert status == {done: "fixed"}, "an obsolete close IS landed work"
    ready, skipped = split_ready(
        (later,), doors={"door_hook": "open"}, predecessor_status=status
    )
    assert [r.repair_id for r in ready] == [2]
    assert skipped == ()


async def test_a_part_still_parks_when_its_predecessor_was_rejected(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """The other two closes keep their meaning: `rejected` retired the work
    and `became_task` moved it elsewhere — in neither case is the foundation
    in the tree, so the dependent must not run."""
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    for label, key in ((CloseLabel.REJECTED, "r"), (CloseLabel.BECAME_TASK, "b")):
        dead = await _seed_repair(selfheal_pool, probe="cmd: true", seed_key=key)
        await store.close_repair(dead, label=label, reason="not landed")
        later = replace(_hook_repair_row(3), after=dead)

        status = await conductor_mod._predecessor_status(selfheal_pool, (later,))

        assert status == {dead: "closed"}, label
        ready, skipped = split_ready(
            (later,), doors={"door_hook": "open"}, predecessor_status=status
        )
        assert ready == (), label
        assert [s.reason for s in skipped] == ["awaiting_predecessor"], label


async def test_a_red_probe_makes_the_refusal_probe_class_whatever_the_judge_wrote(
    selfheal_pool: asyncpg.Pool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Runs 83 and 89 are ONE bug: a refusal caused by a failing probe, filed
    as if the judge had refused the work.

    Run 89's verifier wrote, verbatim, "The diff text matches the prescription
    exactly ... but the registered probe rerun by the conductor after the fix
    returned exit=1" — a red VOICED by the judge, CAUSED by the probe. Reading
    the cause off the verdict field labelled it `verdict`, the canary replayed
    it without the probe, the judge greened it correctly, and the doors shut.

    So the cause is computed from the EVIDENCE THE DECISION WAS MADE ON — the
    Kubernetes reason/message split: the machine-readable cause is stamped by
    the component that owns the fact, never inferred from another's prose.
    """
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: false")
    monkeypatch.setattr(
        conductor_mod, "_rerun_probe", _async_result(("exit=1\nFAIL", False))
    )
    monkeypatch.setattr(
        conductor_mod, "_branch_diff", _async_result("diff --git a/x b/x\n")
    )
    monkeypatch.setattr(
        conductor_mod,
        "_ask_verifier",
        _async_result(
            ("red", "the diff matches exactly, but the probe exited 1", _paid(0.2, 10))
        ),
    )
    monkeypatch.setattr(conductor_mod, "validate_diff_scope", lambda *a, **k: ())
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    context = _RunContext(
        config=ConductorConfig(
            run_type="test", triggered_by="test", repo_root=tmp_path
        ),
        store=store,
        pool=selfheal_pool,
        run_id=run_id,
        tally=conductor_mod._Tally(),
        decoy_ids=frozenset(),
    )

    await conductor_mod._verify_and_land(
        context,
        replace(_hook_repair_row(repair_id), probe="cmd: false"),
        1,
        tmp_path,
        "selfheal/fix-1-0",
        ("cafe1234",),
        fixer=_paid(1.0, 10),
    )

    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert meta["red_cause"] == "probe", "a failing probe owns the refusal"
    # ...and the transcript is kept, so a replay can ask the same question.
    assert "exit=1" in meta["red_probe_transcript"]
