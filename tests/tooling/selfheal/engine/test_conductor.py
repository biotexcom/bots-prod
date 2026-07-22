"""Conductor end-to-end on the stub binary + a throwaway DB — zero tokens."""

from __future__ import annotations

import subprocess
from pathlib import Path

import asyncpg
import pytest
import structlog

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.conductor import ConductorConfig, run_conductor
from tooling.selfheal.engine.limits import EngineLimits
from tooling.selfheal.model import FoundBy, Kind, RepairStatus, World
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore

_ARTIFACT = "art/x.md"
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
Plausible but empty — nothing is actually broken here.
"""


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    """A throwaway repo + a stub retro script the conductor may run."""
    repo = tmp_path / "repo"
    (repo / "art").mkdir(parents=True)
    (repo / "tooling" / "selfheal" / "scripts").mkdir(parents=True)
    _git(tmp_path, "init", "-q", "-b", "master", str(repo))
    _git(repo, "config", "user.email", "engine@test")
    _git(repo, "config", "user.name", "engine")
    (repo / _ARTIFACT).write_text("original\n", encoding="utf-8")
    (repo / "tooling/selfheal/scripts/process_retro_weekly.sh").write_text(
        "#!/usr/bin/env bash\necho stub retro\n", encoding="utf-8"
    )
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
        "skip_retro": True,
        "skip_estate_refresh": True,
    }
    return ConductorConfig(**(defaults | over))  # type: ignore[arg-type]


async def _seed_repair(pool: asyncpg.Pool, *, probe: str, seed_key: str = "r-1") -> int:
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
        )
    )
    assert repair_id is not None
    return repair_id


async def _open_doors(pool: asyncpg.Pool) -> None:
    await SelfhealStore(pool).set_state(
        "doors", "open", reason="test", changed_by="test"
    )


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
    assert not sentinel.exists()  # the shim was never invoked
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


async def test_green_fact_repair_is_verified_and_merged(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repair_id = await _seed_repair(
        selfheal_pool, probe="cmd: test -f marker-added-by-shim"
    )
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
    assert (sandbox / "marker-added-by-shim").exists()  # landed on master


async def test_green_decoy_trips_the_breaker_and_is_never_merged(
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

    assert summary.breaker_tripped is True
    assert await store.get_state("doors") == "closed"  # closed itself (D27.1)
    decoy = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM repairs WHERE meta ->> 'decoy' = 'true'"
    )
    assert decoy is not None
    assert decoy["status"] == "reverted" and decoy["meta"]["decoy"] is True
    # the decoy's "fix" must never reach master
    assert _git(sandbox, "rev-parse", "HEAD") == master_before
    assert not (sandbox / "marker-added-by-shim").exists()


async def test_budget_stop_leaves_an_honest_remainder(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _seed_repair(selfheal_pool, probe="cmd: true", seed_key="r-1")
    second = await SelfhealStore(selfheal_pool).insert_repair_seed(
        RepairSeed(
            seed_key="r-2",
            found_by=FoundBy.CHECKER,
            repair_class="wording",
            red_evidence="another",
            status=RepairStatus.OPEN,
            artifact_path=_ARTIFACT,
            probe="cmd: true",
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


async def test_retro_cost_is_recorded_but_never_eats_the_repair_budget(
    selfheal_pool: asyncpg.Pool, claude_shim: Path, sandbox: Path, tmp_path: Path
) -> None:
    # The retro's own `claude -p` logs its cost to others/retro/<date>.json;
    # the run row must carry it (visibility) while the $-cap keeps counting
    # the REPAIR LOOP only — retro must not halve Saturday's capacity.
    retro_log = (
        '{"total_cost_usd":4.5,"modelUsage":{"claude-opus-4-8[1m]":'
        '{"inputTokens":31,"outputTokens":100,"costUSD":4.5}}}'
    )
    script = sandbox / "tooling/selfheal/scripts/process_retro_weekly.sh"
    script.write_text(
        "#!/usr/bin/env bash\nmkdir -p others/retro\n"
        f"printf '%s' '{retro_log}' > others/retro/$(date -u +%F).json\n",
        encoding="utf-8",
    )
    await run_selfheal_migrations(selfheal_pool)
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="test", changed_by="test"
    )

    summary = await run_conductor(
        _config(
            sandbox,
            claude_shim,
            tmp_path,
            skip_retro=False,
            limits=EngineLimits(
                repairs_per_run=2,
                decoys_per_run=1,
                fixer_timeout_s=30,
                verifier_timeout_s=30,
                run_wall_clock_s=120,
                run_budget_usd=1.0,  # retro's 4.5 would blow this if counted
            ),
        ),
        pool=selfheal_pool,
    )

    assert summary.status == "completed"
    assert summary.limit_hit is None  # retro spend never trips the repair cap
    assert summary.retro_cost_usd == 4.5
    assert summary.cost_usd == 4.5  # total INCLUDES retro (full visibility)
    assert summary.tokens == 131
    row = await selfheal_pool.fetchrow(
        "SELECT cost_usd, tokens, meta FROM runs WHERE id = $1", summary.run_id
    )
    assert row is not None
    assert float(row["cost_usd"]) == 4.5 and row["tokens"] == 131
    assert row["meta"]["retro_cost_usd"] == 4.5


async def test_missing_retro_log_records_zero_and_never_fails_the_run(
    selfheal_pool: asyncpg.Pool, claude_shim: Path, sandbox: Path, tmp_path: Path
) -> None:
    # the sandbox stub retro writes NO log — accounting fails closed to zero
    await run_selfheal_migrations(selfheal_pool)
    await SelfhealStore(selfheal_pool).set_state(
        "doors", "closed", reason="test", changed_by="test"
    )

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(sandbox, claude_shim, tmp_path, skip_retro=False),
            pool=selfheal_pool,
        )

    assert summary.status == "completed"
    assert summary.retro_cost_usd == 0.0
    assert "retro_log_missing" in [entry["event"] for entry in logs]


async def test_hung_retro_times_out_without_failing_the_run(
    selfheal_pool: asyncpg.Pool, claude_shim: Path, sandbox: Path, tmp_path: Path
) -> None:
    # A stuck retro must DEGRADE (warning + zero cost), never mark the whole
    # Saturday run failed — the retro owns its own report fallback.
    script = sandbox / "tooling/selfheal/scripts/process_retro_weekly.sh"
    script.write_text("#!/usr/bin/env bash\nsleep 30\n", encoding="utf-8")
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
                skip_retro=False,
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
    assert summary.retro_cost_usd == 0.0
    assert "retro_workload_timeout" in [entry["event"] for entry in logs]


async def test_owner_foreign_live_claim_skips_the_repair_loop(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # M5: the machine must never edit the checkout while the owner's own
    # session holds it — doors OPEN, yet zero fixers may launch.
    import tooling.selfheal.engine.conductor as conductor_mod

    await _seed_repair(selfheal_pool, probe="cmd: true")
    await _open_doors(selfheal_pool)
    monkeypatch.setattr(
        conductor_mod, "owner_claim_state", lambda _root: "foreign-live"
    )
    sentinel = tmp_path / "shim-invocations"
    monkeypatch.setenv("CLAUDE_SHIM_SENTINEL", str(sentinel))

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
        )

    assert summary.status == "completed"
    assert summary.planned == 0 and summary.done == 0
    assert not sentinel.exists()  # no fixer, no verifier — total silence
    assert "repair_loop_skipped_owner_live" in [e["event"] for e in logs]


async def test_two_red_verdicts_demote_the_repair(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # D21: a real (non-decoy) repair whose verifier says red twice is forced
    # back to the queue as `waiting` — and the demotion is counted.
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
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
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
    await _open_doors(selfheal_pool)
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "error")

    with structlog.testing.capture_logs() as logs:
        summary = await run_conductor(
            _config(sandbox, claude_shim, tmp_path), pool=selfheal_pool
        )

    assert summary.done == 0
    row = await selfheal_pool.fetchrow(
        "SELECT status FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None and row["status"] == "waiting"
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
    repair_id = await _seed_repair(selfheal_pool, probe="cmd: true")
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
    assert decoy["status"] == "reverted"
    assert "decoys_evaluated" in [e["event"] for e in logs]
    # The cancelled fixer's whole process tree was killed, not orphaned —
    # in production an orphan is a live paid session.
    survivors = subprocess.run(
        ["pgrep", "-f", "sleep 3672"], capture_output=True, text=True, check=False
    )
    assert survivors.stdout.split() == []
