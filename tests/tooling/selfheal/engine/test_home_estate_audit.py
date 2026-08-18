"""The passport audit: a stamp, or findings — never both, never a commit.

The gate is MECHANICAL and belongs to the conductor: a passport is stamped
only when the findings array is empty. The model's `verdict` word is
evidence, not authority (owner 2026-08-04 — stamping a skill with known stale
claims restarts its rot clock and silences the checker for a whole TTL).
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import asyncpg
import pytest

import tooling.selfheal.engine.home_estate as home_estate_mod
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.conductor import ConductorConfig, _Tally
from tooling.selfheal.engine.home_estate import (
    HomeContext,
    _ensure_audit_row,
    parse_audit_answer,
    run_home_skill_repairs,
    run_passport_audit,
)
from tooling.selfheal.engine.limits import FROZEN_LIMITS, EngineLimits
from tooling.selfheal.engine.repair_queue import QueuedRepair, fetch_home_skill_repairs
from tooling.selfheal.model import FoundBy, Kind, RepairStatus, World
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore

_SHEET = "CURRENT VERSIONS — extracted mechanically, NOT from memory.\naiogram = 3.30.0"


def _finding(**over: str) -> dict[str, str]:
    base = {
        "file": "SKILL.md",
        "line": "40",
        "claim": "pytest 8.x is current",
        "live_truth": "pytest 9.1.1",
        "source": "https://pypi.org/pypi/pytest/json",
        "severity": "medium",
    }
    return base | over


def _answer(**over: object) -> str:
    base: dict[str, object] = {
        "verdict": "clean",
        "verified_version": "aiogram 3.30.0, checked 2026-08-05",
        "truth_sources": ["https://pypi.org/pypi/aiogram/json"],
        "findings": [],
    }
    return json.dumps(base | over)


def _live_skill(tmp_path: Path, name: str) -> str:
    """A REAL skill dir at an absolute path — what the registry always holds.

    The auditor's cwd IS the skill dir, so a fictional path would only ever
    prove that a subprocess cannot start.
    """
    skill = tmp_path / "home" / "skills" / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("claims pytest 8.x is current\n", encoding="utf-8")
    return str(skill)


async def _seed_home_skill(
    pool: asyncpg.Pool, path: str, *, repair_class: str = "passport_missing"
) -> int:
    await run_selfheal_migrations(pool)
    store = SelfhealStore(pool)
    await store.upsert_artifact(
        ArtifactSeed(path=path, world=World.DEV, kind=Kind.SKILL)
    )
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key=f"audit-{path}",
            found_by=FoundBy.CHECKER,
            repair_class=repair_class,
            red_evidence=f"{path} has no passport",
            status=RepairStatus.OPEN,
            artifact_path=path,
            probe=f"text: {path} carries a passport stamped from a clean audit",
            action=f"Audit {path} against the current-versions fact sheet.",
        )
    )
    assert repair_id is not None
    return repair_id


async def _context(
    pool: asyncpg.Pool, claude_shim: Path, tmp_path: Path
) -> HomeContext:
    # A REAL run row: `repairs.run_id` is a foreign key, so an invented id
    # would only ever prove that the FK works.
    store = SelfhealStore(pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    return HomeContext(
        config=ConductorConfig(
            run_type="manual",
            triggered_by="test",
            claude_bin=str(claude_shim),
            backups_dir=tmp_path / "backups",
        ),
        store=store,
        pool=pool,
        run_id=run_id,
        tally=_Tally(),
        home=tmp_path / "home",
    )


async def _only_repair(pool: asyncpg.Pool, path: str) -> QueuedRepair:
    (repair,) = await fetch_home_skill_repairs(pool, limit=4)
    assert repair.artifact_path == path
    return repair


async def test_a_clean_audit_stamps_the_passport_and_records_no_verifier(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _live_skill(tmp_path, "clean-one")
    repair_id = await _seed_home_skill(selfheal_pool, path)
    monkeypatch.setenv("CLAUDE_SHIM_AUDIT_RESULT", _answer())
    context = await _context(selfheal_pool, claude_shim, tmp_path)

    outcome = await run_passport_audit(
        context, await _only_repair(selfheal_pool, path), fact_sheet=_SHEET
    )

    assert outcome == "stamped"
    artifact = await selfheal_pool.fetchrow(
        "SELECT verified_version, verified_at, truth_sources FROM artifacts "
        "WHERE path = $1",
        path,
    )
    assert artifact is not None
    assert artifact["verified_version"] == "aiogram 3.30.0, checked 2026-08-05"
    assert artifact["verified_at"] is not None
    repair = await selfheal_pool.fetchrow(
        "SELECT status, verdict, verifier_model, commit_sha, meta FROM repairs "
        "WHERE id = $1",
        repair_id,
    )
    assert repair is not None
    assert repair["status"] == "fixed"
    # An audit CHANGES nothing, so no independent verifier judged it and the
    # row must not claim one did. And there is no commit to point at.
    assert repair["verdict"] is None
    assert repair["verifier_model"] is None
    assert repair["commit_sha"] is None
    assert repair["meta"]["passport_stamped"] is True
    assert context.tally.home_cost_usd > 0


async def test_a_clean_verdict_with_findings_is_treated_as_stale_and_stamps_nothing(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _live_skill(tmp_path, "lying-clean")
    await _seed_home_skill(selfheal_pool, path)
    # The model SAYS clean while listing a stale claim. The findings array
    # decides; a word never restarts a rot clock.
    monkeypatch.setenv(
        "CLAUDE_SHIM_AUDIT_RESULT", _answer(verdict="clean", findings=[_finding()])
    )
    context = await _context(selfheal_pool, claude_shim, tmp_path)

    outcome = await run_passport_audit(
        context, await _only_repair(selfheal_pool, path), fact_sheet=_SHEET
    )

    assert outcome == "findings_filed"
    artifact = await selfheal_pool.fetchrow(
        "SELECT verified_version, verified_at FROM artifacts WHERE path = $1", path
    )
    assert artifact is not None
    assert artifact["verified_version"] is None
    assert artifact["verified_at"] is None


async def test_findings_open_one_clustered_row_and_close_the_audit_as_became_task(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _live_skill(tmp_path, "stale-one")
    repair_id = await _seed_home_skill(selfheal_pool, path)
    findings = [_finding(), _finding(line="88", claim="ruff 0.9", live_truth="0.16.1")]
    monkeypatch.setenv(
        "CLAUDE_SHIM_AUDIT_RESULT", _answer(verdict="stale", findings=findings)
    )
    context = await _context(selfheal_pool, claude_shim, tmp_path)

    outcome = await run_passport_audit(
        context, await _only_repair(selfheal_pool, path), fact_sheet=_SHEET
    )

    assert outcome == "findings_filed"
    audit_row = await selfheal_pool.fetchrow(
        "SELECT status, close_label, close_reason FROM repairs WHERE id = $1",
        repair_id,
    )
    assert audit_row is not None
    assert audit_row["status"] == "closed"
    assert audit_row["close_label"] == "became_task"
    new_row = await selfheal_pool.fetchrow(
        "SELECT id, status, repair_class, action, probe, provenance, meta "
        "FROM repairs WHERE id <> $1",
        repair_id,
    )
    assert new_row is not None
    assert new_row["status"] == "open"
    assert new_row["repair_class"] == "skill_content_stale"
    assert new_row["provenance"] == "third_party_text"
    # every finding rides the prescription, each with its own source
    assert "pytest 8.x is current" in new_row["action"]
    assert "ruff 0.9" in new_row["action"]
    assert "https://pypi.org/pypi/pytest/json" in new_row["action"]
    assert new_row["probe"].startswith("text: ")
    assert str(new_row["id"]) in audit_row["close_reason"]


async def test_an_unsourced_finding_is_dropped_and_an_emptied_stale_answer_fails(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _live_skill(tmp_path, "unsourced")
    repair_id = await _seed_home_skill(selfheal_pool, path)
    monkeypatch.setenv(
        "CLAUDE_SHIM_AUDIT_RESULT",
        _answer(verdict="stale", findings=[_finding(source="")]),
    )
    context = await _context(selfheal_pool, claude_shim, tmp_path)

    outcome = await run_passport_audit(
        context, await _only_repair(selfheal_pool, path), fact_sheet=_SHEET
    )

    # Dropping the only finding must NOT quietly turn "stale" into "clean".
    assert outcome == "failed"
    repair = await selfheal_pool.fetchrow(
        "SELECT status, verdict FROM repairs WHERE id = $1", repair_id
    )
    assert repair is not None
    assert repair["status"] == "open"
    assert repair["verdict"] == "red"
    artifact = await selfheal_pool.fetchrow(
        "SELECT verified_at FROM artifacts WHERE path = $1", path
    )
    assert artifact is not None
    assert artifact["verified_at"] is None


async def test_an_unparseable_answer_is_a_failed_attempt_not_a_stamp(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _live_skill(tmp_path, "garbled")
    await _seed_home_skill(selfheal_pool, path)
    monkeypatch.setenv("CLAUDE_SHIM_AUDIT_RESULT", "not json at all")
    context = await _context(selfheal_pool, claude_shim, tmp_path)

    outcome = await run_passport_audit(
        context, await _only_repair(selfheal_pool, path), fact_sheet=_SHEET
    )

    assert outcome == "failed"
    artifact = await selfheal_pool.fetchrow(
        "SELECT verified_at FROM artifacts WHERE path = $1", path
    )
    assert artifact is not None
    assert artifact["verified_at"] is None


async def test_a_stamp_on_an_unknown_path_fails_the_attempt(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The artifact was RETIRED between the queue read and the stamp (the
    # estate refresh sets `invalid_at` when a path disappears). A stamp that
    # wrote nothing is a FAILED attempt, never a silent success.
    path = _live_skill(tmp_path, "vanished")
    repair_id = await _seed_home_skill(selfheal_pool, path)
    repair = await _only_repair(selfheal_pool, path)
    await selfheal_pool.execute(
        "UPDATE artifacts SET invalid_at = now() WHERE path = $1", path
    )
    monkeypatch.setenv("CLAUDE_SHIM_AUDIT_RESULT", _answer())
    context = await _context(selfheal_pool, claude_shim, tmp_path)

    outcome = await run_passport_audit(context, repair, fact_sheet=_SHEET)

    assert outcome == "failed"
    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "open"
    assert row["verdict"] == "red"


async def test_the_manual_audit_never_attaches_to_a_content_fix_row(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    # A skill can hold an OPEN content-fix row (its corrections) while an
    # audit is asked for. The audit must NOT record its outcome on that row:
    # findings would close a legitimate work order `became_task` and file a
    # duplicate of it. It queues its own passport row instead.
    path = _live_skill(tmp_path, "busy-skill")
    fix_id = await _seed_home_skill(
        selfheal_pool, path, repair_class="skill_content_stale"
    )
    store = SelfhealStore(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="owner")

    repair = await _ensure_audit_row(selfheal_pool, store, path, run_id=run_id)

    assert repair is not None
    assert repair.repair_id != fix_id
    assert repair.repair_class == "passport_missing"
    fix_row = await selfheal_pool.fetchrow(
        "SELECT status FROM repairs WHERE id = $1", fix_id
    )
    assert fix_row is not None
    assert fix_row["status"] == "open"  # untouched


async def test_the_manual_audit_reuses_an_open_passport_row(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    path = _live_skill(tmp_path, "already-queued")
    audit_id = await _seed_home_skill(
        selfheal_pool, path, repair_class="passport_missing"
    )
    store = SelfhealStore(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="owner")

    repair = await _ensure_audit_row(selfheal_pool, store, path, run_id=run_id)

    assert repair is not None
    assert repair.repair_id == audit_id


def test_parse_audit_answer_is_fail_closed() -> None:
    assert parse_audit_answer("not json") is None
    assert parse_audit_answer("[]") is None
    assert parse_audit_answer(_answer(verified_version="")) is None
    assert parse_audit_answer(_answer(verdict="maybe")) is None


def test_parse_audit_answer_keeps_a_fully_sourced_finding() -> None:
    answer = parse_audit_answer(_answer(verdict="stale", findings=[_finding()]))

    assert answer is not None
    assert answer.verdict == "stale"
    assert len(answer.findings) == 1
    assert answer.findings[0].source == "https://pypi.org/pypi/pytest/json"


class _CannedSheet:
    """`build_fact_sheet` stand-in — the lane needs only `.render()`."""

    def render(self) -> str:
        return _SHEET


async def test_the_lane_takes_at_most_the_frozen_row_cap(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # cap+1 open home rows: the last is not even planned this run. The cap is
    # enforced by the QUEUE READ's limit, and this pins it behaviorally — the
    # bare-number drift-lock in test_limits.py cannot see a broken read.
    #
    # The row count is DERIVED from the cap, not typed: at a fixed 5 rows this
    # test stopped demonstrating anything the moment the owner raised the cap
    # to 8 (selfheal-f7a T9), and would have gone green while proving nothing.
    cap = FROZEN_LIMITS.home_skill_repairs_per_run
    for n in range(cap + 1):
        await _seed_home_skill(selfheal_pool, _live_skill(tmp_path, f"cap-{n}"))
    monkeypatch.setenv("CLAUDE_SHIM_AUDIT_RESULT", _answer())
    monkeypatch.setattr(home_estate_mod, "build_fact_sheet", _CannedSheet)
    context = await _context(selfheal_pool, claude_shim, tmp_path)

    summary = await run_home_skill_repairs(context)

    assert summary.planned == cap == 8
    assert summary.done == cap
    open_left = await selfheal_pool.fetchval(
        "SELECT count(*) FROM repairs WHERE status = 'open'"
    )
    assert open_left == 1  # the last row waits for the next run


async def test_the_budget_cap_stops_the_lane_mid_queue(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Two rows, a budget one shim session already exceeds ($0.05 > $0.01):
    # the second row must be SKIPPED, not paid for.
    for n in range(2):
        await _seed_home_skill(selfheal_pool, _live_skill(tmp_path, f"budget-{n}"))
    monkeypatch.setenv("CLAUDE_SHIM_AUDIT_RESULT", _answer())
    monkeypatch.setattr(home_estate_mod, "build_fact_sheet", _CannedSheet)
    context = await _context(selfheal_pool, claude_shim, tmp_path)
    tight = replace(context.config, limits=EngineLimits(home_skill_budget_usd=0.01))
    context = replace(context, config=tight)

    summary = await run_home_skill_repairs(context)

    assert summary.planned == 1
    assert summary.done == 1
    assert summary.skipped == 1  # the budget stop, before any spend on row 2


async def test_an_audit_spawn_death_consumes_no_attempt(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An audit that never ran is not an audit that found nothing (§4.3)."""
    path = _live_skill(tmp_path, "target")
    repair_id = await _seed_home_skill(selfheal_pool, path)
    context = await _context(selfheal_pool, claude_shim, tmp_path)
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "crash")

    outcome = await run_passport_audit(
        context, await _only_repair(selfheal_pool, path), fact_sheet=_SHEET
    )

    assert outcome == "env_death"
    row = await selfheal_pool.fetchrow(
        "SELECT status, attempts, verdict FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "open"
    assert row["attempts"] == 0
    assert row["verdict"] is None
