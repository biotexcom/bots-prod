from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime

import asyncpg
import pytest
import pytest_asyncio

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.model import (
    CloseLabel,
    FoundBy,
    Kind,
    RepairStatus,
    World,
)
from tooling.selfheal.store import (
    ArtifactSeed,
    AttemptResult,
    RepairSeed,
    SelfhealStore,
)


@pytest_asyncio.fixture
async def store(selfheal_pool: asyncpg.Pool) -> AsyncIterator[SelfhealStore]:
    await run_selfheal_migrations(selfheal_pool)
    yield SelfhealStore(selfheal_pool)


def _artifact(
    path: str, *, verified_version: str | None = None, subject: str | None = None
) -> ArtifactSeed:
    return ArtifactSeed(
        path=path,
        world=World.DEV,
        kind=Kind.RULE,
        verified_version=verified_version,
        subject=subject,
    )


def _repair(
    seed_key: str,
    *,
    artifact_path: str | None = None,
    red_evidence: str = "evidence long enough to be self-contained " * 2,
    meta: dict[str, object] | None = None,
    status: RepairStatus = RepairStatus.PROPOSAL,
) -> RepairSeed:
    # PROPOSAL by default: most callers pass no artifact, and the queue
    # contract (migration 003) binds an `open` row to a real artifact row.
    return RepairSeed(
        seed_key=seed_key,
        found_by=FoundBy.CHECKER,
        repair_class="rule_text_stale",
        red_evidence=red_evidence,
        status=status,
        artifact_path=artifact_path,
        probe="cmd: true",
        action="fix the thing",
        meta=meta or {},
    )


async def test_upsert_artifact_inserts_then_updates(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    first = await store.upsert_artifact(
        _artifact(".claude/rules/a.md", verified_version="v1")
    )
    second = await store.upsert_artifact(
        _artifact(".claude/rules/a.md", verified_version="v2")
    )

    assert first == second
    rows = await selfheal_pool.fetch(
        "SELECT verified_version FROM artifacts WHERE invalid_at IS NULL"
    )
    assert [r["verified_version"] for r in rows] == ["v2"]


async def test_upsert_preserves_usage_counters(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.upsert_artifact(_artifact(".claude/rules/b.md"))
    await selfheal_pool.execute("UPDATE artifacts SET invocations = 5")

    await store.upsert_artifact(_artifact(".claude/rules/b.md", subject="x"))

    assert await selfheal_pool.fetchval("SELECT invocations FROM artifacts") == 5


async def test_upsert_preserves_a_stamped_passport(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """The estate refresh must not wipe a passport the audit lane stamped.

    The seeder enumerates the estate from the FILESYSTEM and carries no
    passport for anything it does not hardcode, and the conductor re-seeds at
    every run start — so a bare `EXCLUDED` overwrite reset every stamped
    passport to NULL once a week, and the column could hold nothing but the
    seeder's own hardcoded value (f6 2026-08-04).
    """
    stamped_at = datetime(2026, 8, 4, tzinfo=UTC)
    await store.upsert_artifact(_artifact("/root/.claude/skills/x"))
    await store.stamp_passport(
        "/root/.claude/skills/x",
        verified_version="aiogram 3.27",
        verified_at=stamped_at,
        truth_sources=["https://docs.aiogram.dev/"],
    )

    # The estate refresh: the same seed the filesystem walk produces, with no
    # passport on it at all.
    await store.upsert_artifact(_artifact("/root/.claude/skills/x"))

    row = await selfheal_pool.fetchrow(
        "SELECT verified_version, verified_at, truth_sources FROM artifacts "
        "WHERE path = '/root/.claude/skills/x' AND invalid_at IS NULL"
    )
    assert row["verified_version"] == "aiogram 3.27"
    assert row["verified_at"] == stamped_at
    assert row["truth_sources"] == ["https://docs.aiogram.dev/"]


async def test_stamp_passport_reports_an_unknown_path(store: SelfhealStore) -> None:
    """A path no live artifact owns is False, never a silent no-op."""
    assert (
        await store.stamp_passport(
            "/root/.claude/skills/never-registered",
            verified_version="v1",
            verified_at=datetime(2026, 8, 4, tzinfo=UTC),
            truth_sources=[],
        )
        is False
    )


async def test_insert_repair_seed_is_idempotent(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    first = await store.insert_repair_seed(_repair("k-dup"))
    second = await store.insert_repair_seed(_repair("k-dup"))

    assert first is not None
    assert second is None
    assert await selfheal_pool.fetchval("SELECT count(*) FROM repairs") == 1


async def test_repair_seed_resolves_artifact_path(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    artifact_id = await store.upsert_artifact(_artifact(".claude/rules/c.md"))

    await store.insert_repair_seed(
        _repair("k-linked", artifact_path=".claude/rules/c.md")
    )
    await store.insert_repair_seed(_repair("k-orphan", artifact_path="nope.md"))

    linked = await selfheal_pool.fetchrow(
        "SELECT artifact_id FROM repairs WHERE meta ->> 'seed_key' = 'k-linked'"
    )
    orphan = await selfheal_pool.fetchrow(
        "SELECT artifact_id, meta FROM repairs WHERE meta ->> 'seed_key' = 'k-orphan'"
    )
    assert linked is not None and linked["artifact_id"] == artifact_id
    assert orphan is not None and orphan["artifact_id"] is None
    assert orphan["meta"]["unresolved_path"] == "nope.md"


async def test_text_passes_choke_point(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.insert_repair_seed(
        _repair("k-dirty", red_evidence="x​call +998901234567")
    )

    stored = await selfheal_pool.fetchval(
        "SELECT red_evidence FROM repairs WHERE meta ->> 'seed_key' = 'k-dirty'"
    )
    assert "​" not in stored
    assert "[PHONE]" in stored


async def test_state_roundtrip_and_upsert(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.set_state("doors", "closed", reason="construction", changed_by="f1")
    assert await store.get_state("doors") == "closed"

    await store.set_state("doors", "open", reason="trial done", changed_by="owner")

    assert await store.get_state("doors") == "open"
    assert await selfheal_pool.fetchval("SELECT reason FROM state") == "trial done"
    assert await store.get_state("missing") is None


async def test_metrics_insert_and_delete_by_source(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.insert_metric(
        scope="session",
        name="stage_output_tokens",
        value=120,
        recorded_at=datetime(2026, 7, 21, tzinfo=UTC),
        meta={"source": "backfill", "session_id": "s1"},
    )

    assert await selfheal_pool.fetchval("SELECT count(*) FROM metrics") == 1
    assert await store.delete_metrics_by_source("backfill") == 1
    assert await selfheal_pool.fetchval("SELECT count(*) FROM metrics") == 0


async def test_stamp_outcome_sets_holding(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    repair_id = await store.insert_repair_seed(_repair("t1-outcome"))
    assert repair_id is not None

    await store.stamp_outcome(repair_id, "holding")

    row = await selfheal_pool.fetchrow(
        "SELECT outcome FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None and row["outcome"] == "holding"


async def test_merge_repair_meta_preserves_existing_keys(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    repair_id = await store.insert_repair_seed(_repair("t1-merge"))
    assert repair_id is not None

    await store.merge_repair_meta(repair_id, {"fixer_session_id": "s1"})

    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert meta["seed_key"] == "t1-merge"
    assert meta["fixer_session_id"] == "s1"


async def test_merge_run_meta_preserves_existing_keys(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    await store.merge_run_meta(run_id, {"retro_session_id": "s1"})
    await store.merge_run_meta(run_id, {"checkup_session_id": "s2"})

    meta = await selfheal_pool.fetchval("SELECT meta FROM runs WHERE id = $1", run_id)
    assert meta == {"retro_session_id": "s1", "checkup_session_id": "s2"}


async def test_touch_artifact_usage_increments(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.upsert_artifact(_artifact(".claude/rules/usage.md"))
    newer = datetime(2026, 7, 21, tzinfo=UTC)
    older = datetime(2026, 7, 14, tzinfo=UTC)

    await store.touch_artifact_usage(
        ".claude/rules/usage.md", invocations_add=2, last_used_at=newer
    )
    await store.touch_artifact_usage(
        ".claude/rules/usage.md", invocations_add=3, last_used_at=older
    )

    row = await selfheal_pool.fetchrow(
        "SELECT invocations, last_used_at FROM artifacts WHERE path = $1",
        ".claude/rules/usage.md",
    )
    assert row is not None
    assert row["invocations"] == 5
    # GREATEST keeps the newest touch — an out-of-order mine never rewinds it.
    assert row["last_used_at"] == newer


async def test_touch_artifact_usage_ignores_unknown_path(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.touch_artifact_usage(
        "nope.md", invocations_add=1, last_used_at=datetime(2026, 7, 21, tzinfo=UTC)
    )

    assert await selfheal_pool.fetchval("SELECT count(*) FROM artifacts") == 0


async def test_record_package_update_row(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    run_id = await store.insert_run(run_type="manual", triggered_by="test")

    update_id = await store.record_package_update(
        package="package:superpowers",
        from_version="6.1.0",
        to_version="6.1.1",
        from_sha="aaa",
        to_sha="bbb",
        verified_by="claude plugin validate --strict",
        outcome="held",
        run_id=run_id,
        meta={"scope": "user"},
    )

    row = await selfheal_pool.fetchrow(
        "SELECT * FROM package_updates WHERE id = $1", update_id
    )
    assert row is not None
    assert row["package"] == "package:superpowers"
    assert row["from_version"] == "6.1.0"
    assert row["to_version"] == "6.1.1"
    assert row["outcome"] == "held"
    assert row["run_id"] == run_id
    assert row["meta"] == {"scope": "user"}


async def test_meta_string_values_pass_choke_point(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    # meta is sanitized one level deep (the documented seed contract) — pin it.
    await store.insert_repair_seed(
        _repair("k-meta-dirty", meta={"target": "call +998901234567 now"})
    )

    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM repairs WHERE meta ->> 'seed_key' = 'k-meta-dirty'"
    )
    assert meta["target"] == "call [PHONE] now"


async def test_record_attempt_result_never_overwrites_the_prescription(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """`action` is the queue-entry prescription; the fixer gets its own column."""
    await store.upsert_artifact(_artifact(".claude/rules/presc.md"))
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key="presc-1",
            found_by=FoundBy.CHECKER,
            repair_class="rule_text_stale",
            red_evidence="evidence long enough to be self-contained " * 2,
            status=RepairStatus.OPEN,
            artifact_path=".claude/rules/presc.md",
            probe="cmd: true",
            action="do X",
        )
    )
    assert repair_id is not None
    run_id = await store.insert_run(run_type="test", triggered_by="test")

    await store.record_attempt_result(
        repair_id,
        AttemptResult(
            attempts=1,
            status="fixed",
            run_id=run_id,
            tokens=10,
            cost_usd=0.1,
            verdict="green",
            result_summary="I did Y",
        ),
    )

    row = await selfheal_pool.fetchrow(
        "SELECT action, result_summary FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["action"] == "do X"
    assert row["result_summary"] == "I did Y"


def test_attempt_status_is_a_subset_of_repair_status() -> None:
    """The hand-kept Literal must never drift from the enum (type-review #4)."""
    from typing import get_args

    from tooling.selfheal.store import AttemptStatus

    assert set(get_args(AttemptStatus)) <= {m.value for m in RepairStatus}


def test_a_shadowing_row_keeps_its_commit_and_its_green_verdict() -> None:
    """A landed candidate is neither fixed nor failed: the ATTEMPT succeeded
    (a green verdict, a real commit) while the REPAIR has not (the ladder still
    rides). The one-directional guards must admit exactly that shape."""
    result = AttemptResult(
        attempts=1,
        status="shadowing",
        run_id=1,
        tokens=0,
        cost_usd=0.0,
        verdict="green",
        commit_sha="deadbeef",
    )

    assert result.status == "shadowing"


def test_a_red_verdict_still_cannot_claim_the_shadow_status() -> None:
    """A candidate the verifier redded never rides the ladder."""
    with pytest.raises(ValueError, match="red verdict"):
        AttemptResult(
            attempts=1,
            status="shadowing",
            run_id=1,
            tokens=0,
            cost_usd=0.0,
            verdict="red",
        )


def test_attempt_result_guards_refuse_inconsistent_rows() -> None:
    """The __post_init__ one-way implications stay enforced (type-review #5)."""
    with pytest.raises(ValueError, match="commit_sha"):
        AttemptResult(
            attempts=1,
            status="open",
            run_id=1,
            tokens=0,
            cost_usd=0.0,
            commit_sha="abc123",
        )
    with pytest.raises(ValueError, match="green verdict"):
        AttemptResult(
            attempts=1,
            status="open",
            run_id=1,
            tokens=0,
            cost_usd=0.0,
            verdict="green",
        )
    # the reverse nonsense — "fixed" on the verifier's own red — is refused
    # too (step-6 review, type-design finding 5)
    with pytest.raises(ValueError, match="red verdict"):
        AttemptResult(
            attempts=1,
            status="fixed",
            run_id=1,
            tokens=0,
            cost_usd=0.0,
            verdict="red",
        )


def test_an_unlaunchable_open_seed_is_refused_at_construction() -> None:
    """The Python twin of `chk_open_launchable` — fail at the producer."""
    with pytest.raises(ValueError, match="open RepairSeed"):
        RepairSeed(
            seed_key="k",
            found_by=FoundBy.CHECKER,
            repair_class="x",
            red_evidence="e",
            status=RepairStatus.OPEN,
            artifact_path="a.md",
            probe="run it somehow",
            action="fix",
        )


async def test_a_hand_fix_closes_as_fixed_by_hand_with_the_actor(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """Resolution taxonomy (migration 010): outcome and actor are two axes.

    Jira/Bugzilla/GitHub all split them — no tracker has a 'fixed-by-bot'
    enum member. Before 010 a hand-fixed engine row could only lie as
    'obsolete' (the five 2026-08-20 rows); now the outcome says FIXED and
    `resolved_by` says by WHOM.
    """
    repair_id = await store.insert_repair_seed(_repair("hand-fix-1"))
    assert repair_id is not None

    await store.close_repair(
        repair_id,
        label=CloseLabel.FIXED_BY_HAND,
        reason="owner-ordered hand fix, commit abc123",
        resolved_by="human",
    )

    row = await selfheal_pool.fetchrow(
        "SELECT status, close_label, resolved_by FROM repairs WHERE id = $1",
        repair_id,
    )
    assert row is not None
    assert row["status"] == "closed"
    assert row["close_label"] == "fixed_by_hand"
    assert row["resolved_by"] == "human"


async def test_a_machine_fix_records_the_machine_as_the_actor(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    repair_id = await store.insert_repair_seed(_repair("machine-fix-1"))
    assert repair_id is not None
    run_id = await store.insert_run(run_type="test", triggered_by="test")

    await store.record_attempt_result(
        repair_id,
        AttemptResult(
            attempts=1,
            status="fixed",
            run_id=run_id,
            tokens=10,
            cost_usd=0.1,
            verdict="green",
        ),
    )

    row = await selfheal_pool.fetchrow(
        "SELECT status, resolved_by FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "fixed" and row["resolved_by"] == "machine"


async def test_a_demotion_does_not_claim_an_actor(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    repair_id = await store.insert_repair_seed(_repair("demoted-1"))
    assert repair_id is not None
    run_id = await store.insert_run(run_type="test", triggered_by="test")

    await store.record_attempt_result(
        repair_id,
        AttemptResult(
            attempts=2,
            status="waiting",
            run_id=run_id,
            tokens=0,
            cost_usd=0.0,
            verdict="red",
        ),
    )

    row = await selfheal_pool.fetchrow(
        "SELECT resolved_by FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None and row["resolved_by"] is None


async def test_close_repair_requires_label_and_reason(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    repair_id = await store.insert_repair_seed(_repair("close-1"))
    assert repair_id is not None

    await store.close_repair(
        repair_id, label=CloseLabel.OBSOLETE, reason="proved gone at abc123"
    )

    row = await selfheal_pool.fetchrow(
        "SELECT status, close_label, close_reason FROM repairs WHERE id = $1",
        repair_id,
    )
    assert row is not None
    assert row["status"] == "closed"
    assert row["close_label"] == "obsolete"
    assert row["close_reason"] == "proved gone at abc123"


async def test_equip_repair_promotes_a_ripe_proposal(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """Equipping a row that already has 3 distinct-day hits opens it (§4.4)."""
    await store.upsert_artifact(_artifact(".claude/rules/ripe.md"))
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key="ripe-1",
            found_by=FoundBy.COLLISION,
            repair_class="friction",
            red_evidence="evidence long enough to be self-contained " * 2,
            status=RepairStatus.PROPOSAL,
            artifact_path=".claude/rules/ripe.md",
            meta={"hits": 3},
        )
    )
    assert repair_id is not None

    moved = await store.equip_repair(
        repair_id, action="repoint the citation", probe="cmd: true"
    )

    assert moved is True
    row = await selfheal_pool.fetchrow(
        "SELECT status, action, probe FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "open"
    assert row["action"] == "repoint the citation"
    assert row["probe"] == "cmd: true"


async def test_equip_repair_leaves_an_unripe_proposal_alone(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    await store.upsert_artifact(_artifact(".claude/rules/unripe.md"))
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key="unripe-1",
            found_by=FoundBy.COLLISION,
            repair_class="friction",
            red_evidence="evidence long enough to be self-contained " * 2,
            status=RepairStatus.PROPOSAL,
            artifact_path=".claude/rules/unripe.md",
            meta={"hits": 1},
        )
    )
    assert repair_id is not None

    moved = await store.equip_repair(repair_id, action="a", probe="cmd: true")

    assert moved is True
    status = await selfheal_pool.fetchval(
        "SELECT status FROM repairs WHERE id = $1", repair_id
    )
    assert status == "proposal"


async def test_equip_repair_revives_a_parked_row_with_fresh_attempts(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """Re-equipping a `waiting` row IS its revival: open again, attempts 0.

    Run 16: a hand-lifted row kept its 2 stale attempts and was instantly
    re-demoted — the reset must be part of the revival, never a separate
    step a caller can forget.
    """
    await store.upsert_artifact(_artifact(".claude/rules/parked.md"))
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key="parked-1",
            found_by=FoundBy.COLLISION,
            repair_class="friction",
            red_evidence="evidence long enough to be self-contained " * 2,
            status=RepairStatus.OPEN,
            artifact_path=".claude/rules/parked.md",
            action="the original two-home prescription",
            probe="cmd: false",
        )
    )
    assert repair_id is not None
    await selfheal_pool.execute(
        "UPDATE repairs SET status = 'waiting', attempts = 2 WHERE id = $1",
        repair_id,
    )

    moved = await store.equip_repair(
        repair_id, action="the per-home shard", probe="text: judged on the diff"
    )

    assert moved is True
    row = await selfheal_pool.fetchrow(
        "SELECT status, attempts, action, probe FROM repairs WHERE id = $1",
        repair_id,
    )
    assert row is not None
    assert row["status"] == "open" and row["attempts"] == 0
    assert row["action"] == "the per-home shard"
    assert row["probe"] == "text: judged on the diff"


async def test_mark_report_shown_stamps_and_clears_atomically(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    run_id = await store.insert_run(run_type="test", triggered_by="test")
    await store.set_state(
        "report_pending_run",
        str(run_id),
        reason="run finished",
        changed_by="conductor",
    )
    for key in ("rep-1", "rep-2"):
        repair_id = await store.insert_repair_seed(_repair(key))
        assert repair_id is not None
        await selfheal_pool.execute(
            "UPDATE repairs SET status = 'fixed', run_id = $2 WHERE id = $1",
            repair_id,
            run_id,
        )

    # An OLDER run's rows are news too: the flag names only the newest run,
    # so a per-run stamp let every earlier run's outcome leave the owner's
    # channel silently (71 unreported `fixed` rows live, 2026-08-11).
    older_run = await store.insert_run(run_type="test", triggered_by="test")
    older = await store.insert_repair_seed(_repair("rep-old"))
    assert older is not None
    await selfheal_pool.execute(
        "UPDATE repairs SET status = 'fixed', run_id = $2 WHERE id = $1",
        older,
        older_run,
    )
    # A `fixed` row with NO run at all — what `session-start.sh` counts, with
    # no run filter, so a narrower set would nag forever (C1).
    runless = await store.insert_repair_seed(_repair("rep-runless"))
    assert runless is not None
    await selfheal_pool.execute(
        "UPDATE repairs SET status = 'fixed' WHERE id = $1", runless
    )
    # Unattributed CLOSED rows stay out: a retro rejection is not news.
    closed = await store.insert_repair_seed(_repair("rep-closed"))
    assert closed is not None
    await selfheal_pool.execute(
        "UPDATE repairs SET status = 'closed', close_label = 'obsolete', "
        "close_reason = 'not news' WHERE id = $1",
        closed,
    )
    # An `open` row is still moving — never stamped.
    still_open = await store.insert_repair_seed(_repair("rep-open"))
    assert still_open is not None
    # A row whose meta is a jsonb ARRAY (five such rows exist live, from a bad
    # `||`): `meta->>'reported_at'` is always NULL there, so without the type
    # guard it would be re-stamped AND corrupted at every report (C2).
    malformed = await store.insert_repair_seed(_repair("rep-malformed"))
    assert malformed is not None
    await selfheal_pool.execute(
        "UPDATE repairs SET status = 'fixed', meta = '[{\"a\": 1}]'::jsonb "
        "WHERE id = $1",
        malformed,
    )

    stamped = await store.mark_report_shown(run_id)

    assert stamped == 4  # 2 on the flagged run + the older one + the runless
    unstamped = await selfheal_pool.fetchval(
        "SELECT count(*) FROM repairs WHERE run_id = $1 "
        "AND meta ->> 'reported_at' IS NULL",
        run_id,
    )
    assert unstamped == 0
    for untouched in (closed, still_open):
        assert (
            await selfheal_pool.fetchval(
                "SELECT meta ->> 'reported_at' FROM repairs WHERE id = $1", untouched
            )
            is None
        )
    assert (
        await selfheal_pool.fetchval(
            "SELECT jsonb_typeof(meta) FROM repairs WHERE id = $1", malformed
        )
        == "array"
    )
    metric = await selfheal_pool.fetchrow(
        "SELECT value, meta FROM metrics WHERE name = 'report_shown' "
        "AND meta ->> 'run_id' = $1",
        str(run_id),
    )
    assert metric is not None
    assert metric["value"] == 4
    # Which runs the one report covered — the render set, named on the metric.
    assert sorted(metric["meta"]["runs_covered"]) == sorted([run_id, older_run])
    assert await store.get_state("report_pending_run") is None


async def test_equipping_a_revived_row_clears_its_reported_stamp(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """A revived row's NEXT outcome is news again (design ee25a8030 §4.5) —
    and its stored verifier refusal judged the OLD prescription, so the strip
    takes both (post-work type review: a kept verdict_reason fed the next
    fixer a rejection about an action that no longer exists)."""
    await store.upsert_artifact(_artifact("revived.md"))
    repair_id = await store.insert_repair_seed(
        _repair("rep-revived", artifact_path="revived.md")
    )
    assert repair_id is not None
    await selfheal_pool.execute(
        "UPDATE repairs SET status = 'waiting', "
        'meta = meta || \'{"reported_at": "2026-08-01", '
        '"verdict_reason": "the OLD action missed the point"}\'::jsonb '
        "WHERE id = $1",
        repair_id,
    )

    assert await store.equip_repair(repair_id, action="do it", probe="cmd: true")

    row = await selfheal_pool.fetchrow(
        "SELECT status, meta FROM repairs WHERE id = $1", repair_id
    )
    assert row is not None
    assert row["status"] == "open"
    assert "reported_at" not in row["meta"]
    assert "verdict_reason" not in row["meta"]


async def _friction_row(
    store: SelfhealStore, path: str, *, key: str, found_at_days_ago: int = 0
) -> int:
    await store.upsert_artifact(_artifact(path))
    repair_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key=key,
            found_by=FoundBy.SELF_REVIEW,
            repair_class="gate-friction",
            red_evidence="evidence long enough to be self-contained " * 2,
            status=RepairStatus.PROPOSAL,
            artifact_path=path,
        )
    )
    assert repair_id is not None
    if found_at_days_ago:
        await store._pool.execute(
            "UPDATE repairs SET found_at = now() - make_interval(days => $2) "
            "WHERE id = $1",
            repair_id,
            found_at_days_ago,
        )
    return repair_id


async def test_bump_friction_hit_increments_within_the_window(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    repair_id = await _friction_row(store, ".claude/rules/f1.md", key="f-1")

    bumped = await store.bump_friction_hit(
        artifact_path=".claude/rules/f1.md",
        repair_class="gate-friction",
        today=date(2026, 7, 28),
        evidence="tripped again",
    )

    assert bumped == (repair_id, 1)
    meta = await selfheal_pool.fetchval(
        "SELECT meta FROM repairs WHERE id = $1", repair_id
    )
    assert meta["hit_days"] == ["2026-07-28"]


async def test_bump_friction_hit_ignores_a_row_older_than_the_window(
    store: SelfhealStore,
) -> None:
    await _friction_row(store, ".claude/rules/f2.md", key="f-2", found_at_days_ago=90)

    bumped = await store.bump_friction_hit(
        artifact_path=".claude/rules/f2.md",
        repair_class="gate-friction",
        today=date(2026, 7, 28),
        evidence="tripped again",
    )

    assert bumped is None


async def test_a_third_distinct_day_promotes_an_equipped_row(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """The full lane: three distinct days on an equipped row open it."""
    repair_id = await _friction_row(store, ".claude/rules/f3.md", key="f-3")
    await store.equip_repair(repair_id, action="fix it", probe="cmd: true")

    for day in (26, 27, 28):
        hits = await store.bump_friction_hit(
            artifact_path=".claude/rules/f3.md",
            repair_class="gate-friction",
            today=date(2026, 7, day),
            evidence=f"day {day}",
        )
        assert hits is not None

    # equipping a row that is now ripe IS its promotion
    await store.equip_repair(repair_id, action="fix it", probe="cmd: true")
    status = await selfheal_pool.fetchval(
        "SELECT status FROM repairs WHERE id = $1", repair_id
    )
    assert status == "open"


async def test_a_shadowing_sweep_finding_still_counts_as_live(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """hook-shadow C15: a sweep finding riding the ladder is LIVE work on its
    battery — a duplicate seed for the same battery must stay suppressed."""
    await selfheal_pool.execute(
        "INSERT INTO repairs (found_by, repair_class, red_evidence, status, meta) "
        "VALUES ('checker', 'battery_sweep_red', 'e', 'shadowing', "
        '\'{"battery": "b-x.sh"}\'::jsonb)'
    )

    assert await store.has_live_sweep_finding("b-x.sh") is True


async def test_upsert_resolves_the_parent_path_to_an_id(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """A3.2: the seeder names its head by PATH; the upsert resolves the id.

    The estate walk knows paths and nothing else — making it carry ids would
    force a read-back per part on every weekly refresh.
    """
    head_id = await store.upsert_artifact(
        ArtifactSeed(path=".claude/skills/x", world=World.DEV, kind=Kind.SKILL)
    )

    part_id = await store.upsert_artifact(
        ArtifactSeed(
            path=".claude/skills/x/part.md",
            world=World.DEV,
            kind=Kind.SKILL,
            parent_path=".claude/skills/x",
        )
    )

    assert (
        await selfheal_pool.fetchval(
            "SELECT parent_id FROM artifacts WHERE id = $1", part_id
        )
        == head_id
    )


async def test_a_seed_without_a_parent_path_keeps_parent_id_null(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """Every row that is not a part — the overwhelming majority — is unowned."""
    head_id = await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/a.md", world=World.DEV, kind=Kind.RULE)
    )

    assert (
        await selfheal_pool.fetchval(
            "SELECT parent_id FROM artifacts WHERE id = $1", head_id
        )
        is None
    )


async def test_a_part_seeded_before_its_head_resolves_on_the_next_refresh(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """CONTROL over the DO UPDATE branch, which the weekly refresh always takes.

    Out-of-order seeding leaves `parent_id` NULL rather than crashing (T3
    orders heads before parts, so the real walk never does this) — and the
    NEXT refresh repairs it, because the upsert resolves the path on every
    pass, not only at insert.
    """
    part_id = await store.upsert_artifact(
        ArtifactSeed(
            path=".claude/skills/y/part.md",
            world=World.DEV,
            kind=Kind.SKILL,
            parent_path=".claude/skills/y",
        )
    )
    assert (
        await selfheal_pool.fetchval(
            "SELECT parent_id FROM artifacts WHERE id = $1", part_id
        )
        is None
    )

    head_id = await store.upsert_artifact(
        ArtifactSeed(path=".claude/skills/y", world=World.DEV, kind=Kind.SKILL)
    )
    await store.upsert_artifact(
        ArtifactSeed(
            path=".claude/skills/y/part.md",
            world=World.DEV,
            kind=Kind.SKILL,
            parent_path=".claude/skills/y",
        )
    )

    assert (
        await selfheal_pool.fetchval(
            "SELECT parent_id FROM artifacts WHERE id = $1", part_id
        )
        == head_id
    )


async def test_a_part_whose_old_head_is_gone_is_detached_not_left_stale(
    store: SelfhealStore, selfheal_pool: asyncpg.Pool
) -> None:
    """`parent_id = EXCLUDED.parent_id` is a BARE overwrite on purpose (the
    comment right above it in `_UPSERT_ARTIFACT`): when a part's `parent_path`
    no longer resolves to a LIVE row — its old head was retired or renamed —
    the next refresh must clear `parent_id` to NULL, never keep pointing at
    the stale id. A `COALESCE(EXCLUDED.parent_id, artifacts.parent_id)` would
    silently preserve the dangling reference instead, and no test in this
    file (or in test_seed_estate.py/test_estate_sweep.py) seeds a part whose
    head becomes invalid between two upserts (verified locally: with that
    COALESCE mutation applied, all 35 tests in this file plus 83 more across
    test_seed_estate/test_estate_sweep/test_migrate_passports/
    test_repair_queue still pass).
    """
    head_id = await store.upsert_artifact(
        ArtifactSeed(path=".claude/skills/z", world=World.DEV, kind=Kind.SKILL)
    )
    part_id = await store.upsert_artifact(
        ArtifactSeed(
            path=".claude/skills/z/part.md",
            world=World.DEV,
            kind=Kind.SKILL,
            parent_path=".claude/skills/z",
        )
    )
    assert (
        await selfheal_pool.fetchval(
            "SELECT parent_id FROM artifacts WHERE id = $1", part_id
        )
        == head_id
    )
    # The old head is retired (e.g. the sweep's cascade, or a manual move) —
    # its path no longer resolves to a LIVE row.
    await selfheal_pool.execute(
        "UPDATE artifacts SET invalid_at = now() WHERE id = $1", head_id
    )

    # Re-seeded with the SAME parent_path (the file did not move on disk;
    # only its former head stopped being live) — the resolution subquery in
    # `_UPSERT_ARTIFACT` now finds no live row at that path, so it resolves
    # to NULL.
    await store.upsert_artifact(
        ArtifactSeed(
            path=".claude/skills/z/part.md",
            world=World.DEV,
            kind=Kind.SKILL,
            parent_path=".claude/skills/z",
        )
    )

    assert (
        await selfheal_pool.fetchval(
            "SELECT parent_id FROM artifacts WHERE id = $1", part_id
        )
        is None
    ), "a stale parent_id is a dangling reference the next reader trusts"
