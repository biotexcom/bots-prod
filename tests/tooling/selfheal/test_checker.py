from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import asyncpg
import pytest_asyncio
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from tests.boundary_helpers import _REPO_ROOT, iter_repo_files
from tooling.selfheal.checker import (
    _CITATION,
    EPHEMERAL_CYCLE_PATHS,
    ArtifactRow,
    RotSpeedName,
    cited_paths,
    find_unreported_runs,
    run_checker,
    scan_artifact,
    wants_passport_audit,
)
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.model import FoundBy, Kind, RepairStatus, RotSpeed, World
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore

TODAY = date(2026, 7, 22)


@pytest_asyncio.fixture
async def store(selfheal_pool: asyncpg.Pool) -> SelfhealStore:
    await run_selfheal_migrations(selfheal_pool)
    return SelfhealStore(selfheal_pool)


def _row(
    path: str,
    *,
    artifact_id: int = 1,
    rot_speed: RotSpeedName | None = None,
    rot_ttl_days: int | None = None,
    verified_at: datetime | None = None,
    valid_from: datetime | None = None,
) -> ArtifactRow:
    return ArtifactRow(
        artifact_id=artifact_id,
        path=path,
        rot_speed=rot_speed,
        rot_ttl_days=rot_ttl_days,
        verified_at=verified_at,
        valid_from=valid_from or datetime(2026, 1, 1, tzinfo=UTC),
    )


async def _age_artifacts(pool: asyncpg.Pool) -> None:
    """Push every seeded artifact out of the 14-day newborn grace."""
    await pool.execute(
        "UPDATE artifacts SET valid_from = $1", datetime(2026, 1, 1, tzinfo=UTC)
    )


def _write(repo_root: Path, rel: str, text: str) -> None:
    target = repo_root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def test_cited_paths_finds_repo_citations() -> None:
    text = "see tooling/selfheal/store.py and .claude/rules/x.md, not http://a/b.py"

    assert cited_paths(text) == (".claude/rules/x.md", "tooling/selfheal/store.py")


def test_cited_paths_dedups_and_sorts() -> None:
    text = "libs/b.py libs/a.py libs/b.py"

    assert cited_paths(text) == ("libs/a.py", "libs/b.py")


def test_cited_paths_ignores_a_prefix_inside_a_longer_word() -> None:
    # "thai/x.py" must not yield "ai/x.py" — the prefix needs a real boundary.
    assert cited_paths("thai/x.py") == ()


@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(st.text())
def test_cited_paths_never_raises_and_stays_sorted_unique(text: str) -> None:
    found = cited_paths(text)

    assert isinstance(found, tuple)
    assert list(found) == sorted(set(found))


def test_scan_flags_missing_citation_with_fact_probe(tmp_path: Path) -> None:
    _write(tmp_path, ".claude/rules/a.md", "the truth lives in tooling/gone/nope.py")

    findings = scan_artifact(_row(".claude/rules/a.md"), tmp_path, TODAY)

    assert len(findings) == 1
    assert findings[0].reason == "symbol_drift"
    assert findings[0].probe.startswith("cmd: test -e")
    assert "tooling/gone/nope.py" in findings[0].probe
    assert findings[0].seed_key.startswith("checker-drift-")


def test_scan_ignores_ephemeral_cycle_paths(tmp_path: Path) -> None:
    """Run 96 filed three false rot rows for citations of the ledger (1308).

    The dev cycle's plan / hand-off / ledger are DELETED at Post-work BY
    DESIGN (process.md §Where things live), so an instruction file citing
    them legitimately points at nothing between phases — never rot. The
    genuinely dead citation beside them must still be flagged (the control
    that keeps the exemption from widening).
    """
    _write(
        tmp_path,
        ".claude/rules/a.md",
        "at Execute keep docs/development/ledger.md current; the plan is "
        "docs/development/plans/2026-01-01-x-plan.md and the hand-off is "
        "docs/development/handoff/x.md; also see tooling/gone/nope.py",
    )

    findings = scan_artifact(_row(".claude/rules/a.md"), tmp_path, TODAY)

    assert [f.reason for f in findings] == ["symbol_drift"]
    assert "tooling/gone/nope.py" in findings[0].detail


def test_every_ephemeral_exemption_is_still_licensed_by_process_md() -> None:
    """The self-audit the link-checker world lacks (research 2026-08-20).

    A central ignore list rots silently once nobody remembers WHY an entry
    is there — so each exemption must still be justified by the process
    rule that licenses it: process.md must keep calling these artifacts
    EPHEMERAL and keep naming each one. If this fails, either the lifecycle
    changed (drop the exemption — it now hides real rot) or the rule lost
    its lifecycle language (restore it)."""
    process = (_REPO_ROOT / ".claude/rules/process.md").read_text(encoding="utf-8")

    assert "EPHEMERAL" in process
    for entry in EPHEMERAL_CYCLE_PATHS:
        token = entry.rstrip("/").rsplit("/", 1)[-1]
        assert token in process, (
            f"process.md no longer names {token!r} — the {entry!r} exemption "
            "in the checker lost its license"
        )


def test_scan_is_silent_when_every_citation_exists(tmp_path: Path) -> None:
    _write(tmp_path, "libs/real.py", "x = 1")
    _write(tmp_path, ".claude/rules/a.md", "see libs/real.py")

    assert scan_artifact(_row(".claude/rules/a.md"), tmp_path, TODAY) == ()


def test_scan_reads_skill_md_for_a_skill_directory(tmp_path: Path) -> None:
    _write(tmp_path, ".claude/skills/x/SKILL.md", "see tooling/gone/nope.py")

    findings = scan_artifact(_row(".claude/skills/x"), tmp_path, TODAY)

    assert len(findings) == 1
    assert findings[0].reason == "symbol_drift"


def test_scan_respects_newborn_grace(tmp_path: Path) -> None:
    _write(tmp_path, ".claude/rules/a.md", "see tooling/gone/nope.py")
    newborn = datetime(2026, 7, 19, tzinfo=UTC)  # 3 days old

    assert (
        scan_artifact(_row(".claude/rules/a.md", valid_from=newborn), tmp_path, TODAY)
        == ()
    )


def test_scan_ttl_expired_only_with_passport(tmp_path: Path) -> None:
    _write(tmp_path, ".claude/rules/a.md", "no citations here")
    expired = datetime(2026, 4, 13, tzinfo=UTC)  # 100 days before TODAY

    with_passport = scan_artifact(
        _row(".claude/rules/a.md", rot_speed="medium", verified_at=expired),
        tmp_path,
        TODAY,
    )
    without_passport = scan_artifact(
        _row(".claude/rules/a.md", rot_speed="medium", verified_at=None),
        tmp_path,
        TODAY,
    )

    assert len(with_passport) == 1
    assert with_passport[0].reason == "ttl_expired"
    assert with_passport[0].probe.startswith("text: ")
    assert with_passport[0].seed_key == "checker-ttl-.claude/rules/a.md-2026-04-13"
    assert without_passport == ()


def test_scan_ttl_honours_an_explicit_rot_ttl_days(tmp_path: Path) -> None:
    _write(tmp_path, ".claude/rules/a.md", "no citations here")
    verified = datetime(2026, 6, 22, tzinfo=UTC)  # 30 days before TODAY

    fresh = scan_artifact(
        _row(".claude/rules/a.md", rot_ttl_days=60, verified_at=verified),
        tmp_path,
        TODAY,
    )
    stale = scan_artifact(
        _row(".claude/rules/a.md", rot_ttl_days=10, verified_at=verified),
        tmp_path,
        TODAY,
    )

    assert fresh == ()
    assert len(stale) == 1


def test_scan_without_rot_speed_does_symbol_drift_only(tmp_path: Path) -> None:
    _write(tmp_path, ".claude/rules/a.md", "see tooling/gone/nope.py")
    old = datetime(2020, 1, 1, tzinfo=UTC)

    findings = scan_artifact(
        _row(".claude/rules/a.md", verified_at=old), tmp_path, TODAY
    )

    assert [f.reason for f in findings] == ["symbol_drift"]


async def test_run_checker_records_findings_and_metrics(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    _write(tmp_path, ".claude/rules/a.md", "the truth lives in tooling/gone/nope.py")
    await store.upsert_artifact(
        ArtifactSeed(
            path=".claude/rules/a.md",
            world=World.DEV,
            kind=Kind.RULE,
            rot_speed=RotSpeed.MEDIUM,
            verified_at=datetime(2026, 4, 13, tzinfo=UTC),
        )
    )
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )

    assert summary.findings == 2  # symbol_drift + ttl_expired
    rows = await selfheal_pool.fetch(
        "SELECT repair_class, status, found_by, probe FROM repairs ORDER BY id"
    )
    assert {r["repair_class"] for r in rows} == {"rot_symbol_drift", "rot_ttl_expired"}
    assert {r["status"] for r in rows} == {"open"}
    assert {r["found_by"] for r in rows} == {"checker"}
    scores = await selfheal_pool.fetch(
        "SELECT value FROM metrics WHERE name = 'rot_score'"
    )
    assert len(scores) == 1


async def test_run_checker_counts_unpassported_artifacts(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    _write(tmp_path, ".claude/rules/a.md", "clean")
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/a.md", world=World.DEV, kind=Kind.RULE)
    )
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )

    assert summary.passport_missing == 1
    missing = await selfheal_pool.fetchval(
        "SELECT value FROM metrics WHERE name = 'passport_missing'"
    )
    assert missing == 1


async def _home_skill(
    store: SelfhealStore, tmp_path: Path, name: str, *, passported: bool = False
) -> str:
    """A registered home skill at an ABSOLUTE path, as seed_estate seeds it.

    `category` and `rot_speed` are part of "as seed_estate seeds it" — the
    home loop has always set both (`_ROT.get(name, SLOW)`). They were missing
    here while the passport queue selected on the PATH and never read them;
    T6 selects on the truth instead, so the fixture has to tell it.
    """
    skill = tmp_path / "home" / "skills" / name
    skill.mkdir(parents=True, exist_ok=True)
    (skill / "SKILL.md").write_text("a skill\n", encoding="utf-8")
    await store.upsert_artifact(
        ArtifactSeed(
            path=str(skill),
            world=World.DEV,
            kind=Kind.SKILL,
            category="knowledge",
            rot_speed=RotSpeed.SLOW,
            verified_version="checked once" if passported else None,
            verified_at=datetime(2026, 7, 20, tzinfo=UTC) if passported else None,
        )
    )
    return str(skill)


async def test_an_unpassported_home_skill_is_queued_for_audit(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    # Without this the 13 unpassported home skills are invisible forever: no
    # passport means no rot clock, and no rot clock means the checker never
    # speaks about them again.
    path = await _home_skill(store, tmp_path, "unpassported")
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )

    row = await selfheal_pool.fetchrow(
        "SELECT r.status, r.repair_class, r.probe, r.action, r.meta "
        "FROM repairs r JOIN artifacts a ON a.id = r.artifact_id WHERE a.path = $1",
        path,
    )
    assert row is not None
    assert row["status"] == "open"
    assert row["repair_class"] == "passport_missing"
    assert row["probe"].startswith("text: ")
    assert path in row["action"]
    assert row["meta"]["seed_key"].endswith("2026W30")  # the ISO week of TODAY


async def test_a_passported_home_skill_is_not_queued(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    await _home_skill(store, tmp_path, "passported", passported=True)
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )

    assert (
        await selfheal_pool.fetchval(
            "SELECT count(*) FROM repairs WHERE repair_class = 'passport_missing'"
        )
        == 0
    )


async def test_a_repo_skill_is_never_queued_for_a_passport_audit(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    # The audit checks a skill against VENDOR docs; a repo skill's truth is
    # our own transcripts, so it is not this lane's work.
    _write(tmp_path, ".claude/skills/dry/SKILL.md", "our own catalog")
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/skills/dry", world=World.DEV, kind=Kind.SKILL)
    )
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )

    assert (
        await selfheal_pool.fetchval(
            "SELECT count(*) FROM repairs WHERE repair_class = 'passport_missing'"
        )
        == 0
    )


async def test_a_leased_home_skill_is_not_queued_again(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    path = await _home_skill(store, tmp_path, "busy")
    await store.insert_repair_seed(
        RepairSeed(
            seed_key="already-working-on-it",
            found_by=FoundBy.CHECKER,
            repair_class="skill_content_stale",
            red_evidence="someone is already fixing this skill",
            status=RepairStatus.OPEN,
            artifact_path=path,
            probe="text: the claim matches",
            action="fix the claim",
        )
    )
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )

    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 1


async def test_the_passport_seed_key_changes_with_the_iso_week(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    # The key carries the week so the row can RECUR after a terminal close;
    # within one week the seed_key is what stops a duplicate.
    path = await _home_skill(store, tmp_path, "weekly")
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )
    await selfheal_pool.execute(
        "UPDATE repairs SET status = 'closed', close_label = 'became_task', "
        "close_reason = 'audited' WHERE artifact_id IS NOT NULL"
    )
    await run_checker(
        selfheal_pool,
        store,
        repo_root=tmp_path,
        run_id=run_id,
        today=TODAY + timedelta(days=7),
    )

    keys = [
        r["meta"]["seed_key"]
        for r in await selfheal_pool.fetch(
            "SELECT meta FROM repairs WHERE repair_class = 'passport_missing' "
            "ORDER BY id"
        )
    ]
    assert len(keys) == 2
    assert keys[0].endswith("2026W30")
    assert keys[1].endswith("2026W31")
    assert path in keys[0]


async def test_run_checker_skips_leased_artifacts(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    _write(tmp_path, ".claude/rules/a.md", "the truth lives in tooling/gone/nope.py")
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/a.md", world=World.DEV, kind=Kind.RULE)
    )
    await store.insert_repair_seed(
        RepairSeed(
            seed_key="already-queued",
            found_by=FoundBy.CHECKER,
            repair_class="rule_text_stale",
            red_evidence="someone is already fixing this artifact",
            status=RepairStatus.OPEN,
            artifact_path=".claude/rules/a.md",
            probe="cmd: true",
            action="fix the thing",
        )
    )
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )

    assert summary.findings == 0
    assert summary.skipped_leased == 1
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 1


async def test_a_shadowing_repair_leases_its_artifact(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """A candidate riding the ladder for two weeks must not collect a fresh rot
    row every Saturday — the lease covers `shadowing` exactly as it covers
    `open` and `waiting`."""
    _write(tmp_path, ".claude/rules/a.md", "the truth lives in tooling/gone/nope.py")
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/a.md", world=World.DEV, kind=Kind.RULE)
    )
    await store.insert_repair_seed(
        RepairSeed(
            seed_key="riding-the-ladder",
            found_by=FoundBy.CHECKER,
            repair_class="rule_text_stale",
            red_evidence="the candidate for this artifact is live on the ladder",
            status=RepairStatus.SHADOWING,
            artifact_path=".claude/rules/a.md",
            probe="cmd: true",
            action="fix the thing",
        )
    )
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )

    assert summary.findings == 0
    assert summary.skipped_leased == 1
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 1


async def test_run_checker_skips_package_and_memory_kinds(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    await store.upsert_artifact(
        ArtifactSeed(path="package:superpowers", world=World.DEV, kind=Kind.PACKAGE)
    )
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )

    assert summary.findings == 0
    assert summary.passport_missing == 0


async def test_run_checker_is_idempotent(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    _write(tmp_path, ".claude/rules/a.md", "the truth lives in tooling/gone/nope.py")
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/a.md", world=World.DEV, kind=Kind.RULE)
    )
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    first = await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )
    # the first run's own finding now leases the artifact — drop it so the
    # rerun re-detects and is stopped by the seed key alone, not the lease.
    await selfheal_pool.execute("UPDATE repairs SET status = 'fixed'")
    second = await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )

    assert first.findings == 1
    assert second.findings == 0
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 1


async def test_run_checker_tolerates_a_missing_artifact_file(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/gone.md", world=World.DEV, kind=Kind.RULE)
    )
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    summary = await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )

    assert summary.findings == 0


def test_grace_window_boundary(tmp_path: Path) -> None:
    _write(tmp_path, ".claude/rules/a.md", "see tooling/gone/nope.py")
    exactly_14 = datetime(2026, 7, 22, tzinfo=UTC) - timedelta(days=14)

    # 14 days old is out of grace; 13 is still inside it.
    assert scan_artifact(
        _row(".claude/rules/a.md", valid_from=exactly_14), tmp_path, TODAY
    )
    assert (
        scan_artifact(
            _row(".claude/rules/a.md", valid_from=exactly_14 + timedelta(days=1)),
            tmp_path,
            TODAY,
        )
        == ()
    )


def test_every_rot_finding_carries_an_action() -> None:
    """A queued row without a prescription is unlaunchable (migration 003)."""
    row = ArtifactRow(
        artifact_id=1,
        path=".claude/rules/x.md",
        rot_speed="fast",
        rot_ttl_days=30,
        verified_at=datetime(2020, 1, 1, tzinfo=UTC),
        valid_from=datetime(2020, 1, 1, tzinfo=UTC),
    )
    findings = scan_artifact(row, Path("/nonexistent-repo-root"), TODAY)

    assert findings
    assert all(f.action.strip() for f in findings)


async def _finished_run(pool: asyncpg.Pool, *, days_ago: int) -> int:
    run_id: int = await pool.fetchval(
        "INSERT INTO runs (run_type, triggered_by, finished_at) "
        "VALUES ('saturday', 'timer', now() - make_interval(days => $1)) "
        "RETURNING id",
        days_ago,
    )
    return run_id


async def test_a_run_stuck_running_for_seven_days_becomes_a_finding(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """A crash inside the run close leaves `status='running'` forever —
    invisible to the finished-runs query, so it needs its own arm."""
    stuck: int = await selfheal_pool.fetchval(
        "INSERT INTO runs (run_type, triggered_by, started_at) "
        "VALUES ('saturday', 'timer', now() - make_interval(days => 9)) "
        "RETURNING id"
    )
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/selfheal.md", world=World.DEV, kind=Kind.RULE)
    )

    opened = await find_unreported_runs(
        selfheal_pool, store, run_id=stuck, now=datetime.now(UTC)
    )

    assert opened == 1
    row = await selfheal_pool.fetchrow(
        "SELECT status, red_evidence FROM repairs WHERE repair_class = 'report_missing'"
    )
    assert row is not None
    # PROPOSAL, not open (run 77): the fixer queue reads `open`, and only an
    # ATTENDED session can render a chat report — paging an agent for it burned
    # six sessions across three rows before this changed.
    assert row["status"] == "proposal"
    assert "never closed at all" in row["red_evidence"]


def test_the_report_probe_is_valid_bash(tmp_path: Path) -> None:
    """`bash -n`-clean — a probe no shell can parse recirculates forever."""
    import subprocess

    from tooling.selfheal import checker as checker_mod

    body = checker_mod._report_probe(3).removeprefix("cmd: ")
    script = tmp_path / "probe.sh"
    script.write_text(body + "\n", encoding="utf-8")
    assert subprocess.run(["bash", "-n", str(script)], check=False).returncode == 0


async def test_a_run_unreported_for_seven_days_becomes_a_finding(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    stale = await _finished_run(selfheal_pool, days_ago=9)
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/selfheal.md", world=World.DEV, kind=Kind.RULE)
    )

    opened = await find_unreported_runs(
        selfheal_pool, store, run_id=stale, now=datetime.now(UTC)
    )

    assert opened == 1
    row = await selfheal_pool.fetchrow(
        "SELECT status, action, red_evidence, probe FROM repairs "
        "WHERE repair_class = 'report_missing'"
    )
    assert row is not None
    assert row["status"] == "proposal"
    # The offending run rides in the EVIDENCE now; the action names the human
    # who can act, because the row is one grouped condition, not one per run.
    assert str(stale) in row["red_evidence"]
    assert "ATTENDED SESSION ONLY" in row["action"]


async def test_a_reported_run_produces_no_finding(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    reported = await _finished_run(selfheal_pool, days_ago=9)
    await store.insert_metric(
        scope="estate",
        name="report_shown",
        value=1.0,
        recorded_at=datetime.now(UTC),
        meta={"run_id": str(reported)},
    )

    opened = await find_unreported_runs(
        selfheal_pool, store, run_id=reported, now=datetime.now(UTC)
    )

    assert opened == 0


async def test_a_fresh_unreported_run_is_left_alone(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """Inside the window the owner simply has not opened a session yet."""
    fresh = await _finished_run(selfheal_pool, days_ago=2)

    assert (
        await find_unreported_runs(
            selfheal_pool, store, run_id=fresh, now=datetime.now(UTC)
        )
        == 0
    )


def test_a_longer_extension_never_yields_a_phantom_citation() -> None:
    """Repair 550's true root cause, in one line from the live ruler.

    `.sha256` ends in nothing the alternation knows, but `.sh` is a PREFIX of
    it — so the regex invented `.claude/approved-config.sh`, a file that has
    never existed, and the row's `grep -qF` probe matched the substring
    forever. Two fixer attempts died against an impossible prescription.
    """
    line = "re-stamp `.claude/approved-config.sha256`; journal + own commit."

    assert cited_paths(line) == ()


def test_a_real_sh_citation_still_extracts() -> None:
    assert cited_paths("see .claude/hooks/x.sh now") == (".claude/hooks/x.sh",)
    # Trailing sentence punctuation is not a word character, so it still ends
    # the citation cleanly.
    assert cited_paths("see tooling/dry/check.sh.") == ("tooling/dry/check.sh",)


def test_the_fixed_regex_only_ever_loses_phantoms() -> None:
    """Corpus guard: the boundary may drop phantoms and NOTHING else.

    Walks the real estate text (every rule, the dev brain, every hook) and
    compares the OLD pattern against the new one: every token the fix loses
    must be a strict prefix of a longer token the new set still yields.
    """
    old = re.compile(_CITATION.pattern.removesuffix(r"(?![\w])"))
    # iter_repo_files, never a raw walk: a leftover worktree copy would drag a
    # second checkout of the estate into the corpus (tree-walk drift-lock).
    corpus = (
        *iter_repo_files(suffix=".md", under=".claude/rules"),
        *iter_repo_files(suffix=".sh", under=".claude/hooks"),
        *(p for p in iter_repo_files(suffix="CLAUDE.md") if p.parent == _REPO_ROOT),
    )
    texts = [
        path.read_text(encoding="utf-8", errors="replace")
        for path in sorted(corpus)
        if path.is_file()
    ]
    assert texts, "the corpus must not be empty — it is the whole proof"

    for text in texts:
        before = set(old.findall(text))
        after = set(cited_paths(text))
        assert after <= before, "the boundary must never ADD a citation"
        for lost in before - after:
            # A dropped token was a PHANTOM exactly when the text continues it
            # with another word character — `.sh` inside `.sha256`.
            assert re.search(re.escape(lost) + r"\w", text), (
                f"{lost} disappeared and is no phantom"
            )


async def test_many_unreported_runs_become_ONE_grouped_finding(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """Run 77: three stale runs became three rows (741/742/743), each burning
    two fixer attempts before parking.

    One CONDITION is one alert: Alertmanager groups by labels, PagerDuty
    dedups by key — the offending instances ride INSIDE the single row.
    """
    first = await _finished_run(selfheal_pool, days_ago=9)
    second = await _finished_run(selfheal_pool, days_ago=11)
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/selfheal.md", world=World.DEV, kind=Kind.RULE)
    )

    opened = await find_unreported_runs(
        selfheal_pool, store, run_id=second, now=datetime.now(UTC)
    )

    assert opened == 1
    rows = await selfheal_pool.fetch(
        "SELECT red_evidence, status FROM repairs WHERE repair_class = 'report_missing'"
    )
    assert len(rows) == 1
    assert str(first) in rows[0]["red_evidence"]
    assert str(second) in rows[0]["red_evidence"]


async def test_the_finding_resolves_itself_when_the_debt_is_paid(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """An alert is a LIVE query, not a record of a past event: when the
    condition stops holding it closes itself (Alertmanager `resolved`,
    PagerDuty resolve, Jira condition-close) — never by a timer, which would
    hide real debt (the stale-bot anti-pattern), and never by an agent
    attempt, because no headless fixer can render a chat report to the owner.
    """
    stale = await _finished_run(selfheal_pool, days_ago=9)
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/selfheal.md", world=World.DEV, kind=Kind.RULE)
    )
    await find_unreported_runs(
        selfheal_pool, store, run_id=stale, now=datetime.now(UTC)
    )
    await store.insert_metric(
        scope="estate",
        name="report_shown",
        value=1.0,
        recorded_at=datetime.now(UTC),
        meta={"run_id": str(stale)},
    )

    opened = await find_unreported_runs(
        selfheal_pool, store, run_id=stale, now=datetime.now(UTC)
    )

    assert opened == 0
    row = await selfheal_pool.fetchrow(
        "SELECT status, close_label FROM repairs WHERE repair_class = 'report_missing'"
    )
    assert row is not None
    assert row["status"] == "closed"
    assert row["close_label"] == "obsolete"


async def _queue_for(
    store: SelfhealStore,
    selfheal_pool: asyncpg.Pool,
    tmp_path: Path,
    seed: ArtifactSeed,
) -> int:
    """Run the checker over ONE seeded artifact; return how many rows it filed."""
    await store.upsert_artifact(seed)
    await _age_artifacts(selfheal_pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    summary = await run_checker(
        selfheal_pool, store, repo_root=tmp_path, run_id=run_id, today=TODAY
    )
    return summary.findings


async def test_a_repo_knowledge_skill_is_queued_for_a_passport(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """A1.1: select by TRUTH, not by address.

    `is_home_skill` asked "does this path start with a slash", which stops
    being the question the moment a knowledge skill lives in the repo (f7b).
    """
    _write(tmp_path, ".claude/skills/writing-python/SKILL.md", "clean")

    findings = await _queue_for(
        store,
        selfheal_pool,
        tmp_path,
        ArtifactSeed(
            path=".claude/skills/writing-python",
            world=World.DEV,
            kind=Kind.SKILL,
            category="knowledge",
            rot_speed=RotSpeed.SLOW,
        ),
    )

    assert findings == 1
    assert (
        await selfheal_pool.fetchval(
            "SELECT repair_class FROM repairs ORDER BY id DESC LIMIT 1"
        )
        == "passport_missing"
    )


async def test_a_clockless_part_is_never_queued(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """C3, the phase's load-bearing rule: no clock => off the whole freshness
    regime. Without it, 139 fresh part rows would flood the audit queue the
    week f7a lands and burn eight paid audits on files f7b moves days later."""
    _write(tmp_path, ".claude/skills/writing-python/SKILL.md", "clean")
    _write(tmp_path, ".claude/skills/writing-python/testing.md", "clean")
    await store.upsert_artifact(
        ArtifactSeed(
            path=".claude/skills/writing-python",
            world=World.DEV,
            kind=Kind.SKILL,
            category="knowledge",
            rot_speed=RotSpeed.SLOW,
            verified_at=datetime(2026, 7, 1, tzinfo=UTC),
        )
    )

    findings = await _queue_for(
        store,
        selfheal_pool,
        tmp_path,
        ArtifactSeed(
            path=".claude/skills/writing-python/testing.md",
            world=World.DEV,
            kind=Kind.SKILL,
            category="knowledge",
            rot_speed=None,
            parent_path=".claude/skills/writing-python",
        ),
    )

    assert findings == 0


async def test_a_command_row_with_a_passport_is_never_ttl_checked(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """A5: the RECORD lives here, the CHECK belongs to selfheal-f10.

    A clockless command carries its stamp without the checker acting on it,
    so A5 needs no kind-specific special case.
    """
    _write(tmp_path, ".claude/commands/audit.md", "clean")

    findings = await _queue_for(
        store,
        selfheal_pool,
        tmp_path,
        ArtifactSeed(
            path=".claude/commands/audit.md",
            world=World.DEV,
            kind=Kind.COMMAND,
            verified_at=datetime(2026, 1, 1, tzinfo=UTC),
            rot_speed=None,
        ),
    )

    assert findings == 0


async def test_a_utility_skill_is_not_queued(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """The three doing-skills: their regime is A5 + f10, not the fact sheet.

    Comparing a tool against vendor documentation proves nothing — knowledge
    rots from outside, a tool rots from inside.
    """
    _write(tmp_path, ".claude/skills/webapp-lint/SKILL.md", "clean")

    findings = await _queue_for(
        store,
        selfheal_pool,
        tmp_path,
        ArtifactSeed(
            path=".claude/skills/webapp-lint",
            world=World.DEV,
            kind=Kind.SKILL,
            category="utility",
            rot_speed=RotSpeed.SLOW,
        ),
    )

    assert findings == 0


async def test_an_unpassported_home_knowledge_skill_is_still_queued(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """No regression: docker-patterns / docker-networking-images are exactly
    this shape today (2 of the 24 knowledge rows carry no passport)."""
    findings = await _queue_for(
        store,
        selfheal_pool,
        tmp_path,
        ArtifactSeed(
            path=str(tmp_path / "skills/docker-patterns"),
            world=World.DEV,
            kind=Kind.SKILL,
            category="knowledge",
            rot_speed=RotSpeed.FAST,
        ),
    )

    assert findings == 1


def test_wants_passport_audit_requires_kind_skill() -> None:
    """A1.1's OTHER clause: category='knowledge' alone is not enough.

    Only a `kind='skill'` row is a skill artifact at all — `category` is a
    free-text column no schema CHECK ties to `kind`, so a rule or brain row
    that somehow carries category='knowledge' must still be rejected. No
    existing test seeds a non-skill row with category='knowledge': every
    `wants_passport_audit`/checker test fixes kind and category together, so
    dropping this clause alone leaves the whole suite green (verified by
    removing it locally: 41/41 tests in this file still pass).
    """
    row = ArtifactRow(
        artifact_id=1,
        path=".claude/rules/x.md",
        rot_speed="slow",
        rot_ttl_days=None,
        verified_at=None,
        valid_from=datetime(2026, 1, 1, tzinfo=UTC),
        kind="rule",
        category="knowledge",
    )

    assert wants_passport_audit(row) is False


def test_a_head_scans_only_its_own_skill_md(tmp_path: Path) -> None:
    """A3.2 precedence: the part row wins; the head covers SKILL.md alone.

    CONTROL — no production change ships with it. Without the pin, a later
    "helpful" edit that makes a head read its whole subtree would double-report
    every part's stale citation and fire the head's clock for content that
    moved out of it.
    """
    # The head's OWN citation must RESOLVE, or the head reports its own drift
    # and the test passes for the wrong reason (caught while writing it).
    _write(tmp_path, "libs/here.py", "x = 1\n")
    _write(tmp_path, ".claude/skills/x/SKILL.md", "see libs/here.py\n")
    _write(tmp_path, ".claude/skills/x/part.md", "see libs/gone/away.py\n")

    head = scan_artifact(_row(".claude/skills/x"), tmp_path, TODAY)
    part = scan_artifact(
        _row(".claude/skills/x/part.md", artifact_id=2), tmp_path, TODAY
    )

    assert head == (), "the head must not answer for a part's citation"
    assert [f.reason for f in part] == ["symbol_drift"]
    assert "libs/gone/away.py" in part[0].detail
