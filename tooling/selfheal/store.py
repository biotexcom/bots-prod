"""The selfheal DB write choke point (design D29-C2).

Every text value reaching the database passes `sanitize_for_db` HERE, so no
caller can forget it. The store RAISES asyncpg errors (callers own the
degrade policy — the `libs.llm.capture.repo` shape); the single exception is
the seed-idempotency duplicate, which is a normal rerun outcome, not a fault.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal

import asyncpg

from tooling.selfheal.journal_meta import (
    FRICTION_WINDOW_DAYS,
    PROMOTION_HITS,
    merge_friction_hit,
)
from tooling.selfheal.model import (
    CloseLabel,
    FoundBy,
    Importance,
    Kind,
    Provenance,
    RepairStatus,
    RotSpeed,
    World,
)
from tooling.selfheal.sanitize import sanitize_for_db


@dataclass(frozen=True, slots=True)
class ArtifactSeed:
    """One estate artifact passport row, as the seeds produce it."""

    path: str
    world: World
    kind: Kind
    category: str | None = None
    subject: str | None = None
    rot_speed: RotSpeed | None = None
    verified_version: str | None = None
    verified_at: datetime | None = None
    has_guard: bool = False
    has_battery: bool = False
    importance: Importance = Importance.NORMAL
    meta: dict[str, object] = field(default_factory=dict)
    #: The HEAD this row is a part of, as a registry path. Resolved to
    #: `parent_id` inside the upsert, so the seeder never needs an id.
    parent_path: str | None = None


@dataclass(frozen=True, slots=True)
class RepairSeed:
    """One queued repair, keyed by `seed_key` for rerun-safe seeding."""

    seed_key: str
    found_by: FoundBy
    repair_class: str
    red_evidence: str
    status: RepairStatus
    provenance: Provenance = Provenance.OWN_SESSION
    artifact_path: str | None = None
    probe: str | None = None
    #: The PRESCRIPTION — what to do about it, written when the row is
    #: queued and never overwritten by an attempt (migration 003 CHECKs it
    #: for `open` rows).
    action: str | None = None
    meta: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # Mirror of the DB's `chk_open_launchable` (003+004): fail at the
        # PRODUCER, with a named error, instead of a CheckViolationError
        # deep inside a Saturday run. Artifact RESOLUTION stays the DB's.
        if self.status is RepairStatus.OPEN and not (
            self.action
            and self.artifact_path
            and self.probe is not None
            and self.probe.startswith(("cmd: ", "text: "))
        ):
            raise ValueError("an open RepairSeed needs action + artifact + probe")


# Closed sets mirroring migration 001's CHECK constraints (repo norm:
# Literal, never a bare str) — a typo goes red at mypy, not at the DB.
# `running` (the insert-time DEFAULT) is deliberately absent: RunResult only
# ever records a FINISHED run.
RunRowStatus = Literal["completed", "failed", "timeout", "budget_stop", "deferred"]
LimitHit = Literal["time", "budget", "attempts", "env"]
#: `state` key naming the run whose report the owner has not seen yet.
REPORT_PENDING_KEY = "report_pending_run"

AttemptStatus = Literal["open", "fixed", "reverted", "waiting", "shadowing"]
#: The statuses a LANDED attempt may claim — it has a commit and a green
#: verdict. `shadowing` is the candidate half of that pair: the attempt landed,
#: the repair waits out the ladder (selfheal-hook-shadow §4.9).
_LANDED_STATUSES = frozenset({"fixed", "shadowing"})
Verdict = Literal["green", "red"]
GreenTier = Literal["fact", "model_opinion"]
Outcome = Literal["holding", "recurred"]
PackageOutcome = Literal["held", "rolled_back"]


@dataclass(frozen=True, slots=True)
class RunResult:
    """A run's closing numbers — the honest remainder (D22)."""

    status: RunRowStatus
    planned: int
    done: int
    skipped: int
    limit_hit: LimitHit | None
    tokens: int
    cost_usd: float
    meta: dict[str, object] = field(default_factory=dict)
    #: True when the run DID something (planned/skipped/demoted/sweep) and
    #: therefore owes the owner a chat report (design §4.8).
    report_pending: bool = False


@dataclass(frozen=True, slots=True)
class AttemptResult:
    """One repair attempt's outcome, as the conductor records it.

    The consistency guards are one-directional: a `fixed` row normally
    carries a commit_sha, but the home lane fixes files outside git and has
    none, so the reverse implication does not hold.
    """

    attempts: int
    status: AttemptStatus
    run_id: int
    tokens: int
    cost_usd: float
    verdict: Verdict | None = None
    verifier_model: str | None = None
    green_tier: GreenTier | None = None
    commit_sha: str | None = None
    #: The fixer's after-the-fact summary. It used to be written into
    #: `action`, destroying the prescription on the first green fix (f5a).
    result_summary: str | None = None
    provisional_until_uses: int | None = None

    def __post_init__(self) -> None:
        # `shadowing` shares every landed-attempt property with `fixed` — a real
        # commit and a green verdict — and differs only in what it claims about
        # the REPAIR (selfheal-hook-shadow §4.9). So it joins each set below,
        # and the messages stay one-directional.
        if self.commit_sha is not None and self.status not in _LANDED_STATUSES:
            raise ValueError("commit_sha only lands on a fixed or shadowing repair")
        if self.verdict == "green" and self.status not in _LANDED_STATUSES:
            raise ValueError("a green verdict must record status='fixed'/'shadowing'")
        if self.verdict == "red" and self.status in _LANDED_STATUSES:
            raise ValueError("a red verdict cannot record status='fixed'/'shadowing'")


def _clean(value: str | None) -> str | None:
    return None if value is None else sanitize_for_db(value)


def _clean_meta(meta: dict[str, object]) -> dict[str, object]:
    """Sanitize string values one level deep (nested blobs are not seeded)."""
    return {
        key: sanitize_for_db(value) if isinstance(value, str) else value
        for key, value in meta.items()
    }


_UPSERT_ARTIFACT = """\
INSERT INTO artifacts (
    path, world, kind, category, subject, rot_speed, verified_version,
    verified_at, has_guard, has_battery, importance, meta, parent_id
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12,
    -- The seeder walks the FILESYSTEM and knows paths, not ids; resolving the
    -- head here keeps the walk from reading the registry back per part.
    (SELECT id FROM artifacts WHERE path = $13 AND invalid_at IS NULL))
ON CONFLICT (path) WHERE invalid_at IS NULL DO UPDATE SET
    world = EXCLUDED.world,
    kind = EXCLUDED.kind,
    category = EXCLUDED.category,
    subject = EXCLUDED.subject,
    -- COALESCE for the same reason as the passport pair below: the clock is
    -- as much of the passport as the date. A bare overwrite reset a stamped
    -- command's rot_speed to NULL on the next refresh (selfheal-f7a), and would erase
    -- the per-part clock f7b assigns. A seed that CARRIES a speed still wins
    -- (every home skill does), so clearing one stays a deliberate UPDATE.
    rot_speed = COALESCE(EXCLUDED.rot_speed, artifacts.rot_speed),
    -- COALESCE, never a bare EXCLUDED: the seeder enumerates the estate from
    -- the FILESYSTEM and knows no passport but the one it hardcodes, so a
    -- bare overwrite reset every stamped passport to NULL on the next estate
    -- refresh — and the conductor refreshes at every run start. The passport
    -- column could therefore hold nothing the seeder did not carry itself
    -- (f6 2026-08-04). A seed that CARRIES a passport still wins; clearing
    -- one is a deliberate act, never a side effect of the weekly refresh.
    verified_version = COALESCE(
        EXCLUDED.verified_version, artifacts.verified_version),
    verified_at = COALESCE(EXCLUDED.verified_at, artifacts.verified_at),
    has_guard = EXCLUDED.has_guard,
    has_battery = EXCLUDED.has_battery,
    importance = EXCLUDED.importance,
    meta = EXCLUDED.meta,
    -- EXCLUDED carries the value the VALUES subquery already resolved, so a
    -- part seeded before its head (or re-parented later) is repaired by the
    -- NEXT refresh instead of keeping a stale owner forever.
    parent_id = EXCLUDED.parent_id
RETURNING id
"""

#: The audit lane's only write: stamp a passport on a LIVE artifact row.
#: `invalid_at IS NULL` keeps a superseded row unstampable (the registry
#: closes a window, it never DELETEs), and RETURNING lets the caller tell a
#: real stamp from a path no artifact owns — a silent no-op would read as a
#: successful passport in the audit's own report.
_STAMP_PASSPORT = """\
UPDATE artifacts SET
    verified_version = $2,
    verified_at = $3,
    truth_sources = $4
WHERE path = $1 AND invalid_at IS NULL
RETURNING id
"""

_INSERT_REPAIR = """\
INSERT INTO repairs (
    artifact_id, found_by, repair_class, provenance, red_evidence, status,
    probe, meta, action
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
RETURNING id
"""

#: Equipping a row that is ALREADY ripe (3 distinct-day hits, §4.4) and has an
#: artifact promotes it in the same statement — one round trip, no race window.
_EQUIP_REPAIR = """\
UPDATE repairs SET
    action = $2,
    probe = $3,
    -- A revived row's NEXT outcome is news again: without the strip it would
    -- look pre-reported and never reach the owner's channel (design
    -- ee25a8030 §4.5). verdict_reason goes with it — the refusal judged the
    -- OLD prescription, and this statement installs a fresh one (post-work
    -- type review).
    meta = meta - 'reported_at' - 'verdict_reason',
    status = CASE
        WHEN status = 'proposal'
         AND artifact_id IS NOT NULL
         AND coalesce((meta ->> 'hits')::int, 0) >= $4 THEN 'open'
        WHEN status = 'waiting'
         AND artifact_id IS NOT NULL THEN 'open'
        ELSE status
    END,
    attempts = CASE WHEN status = 'waiting' THEN 0 ELSE attempts END,
    updated_at = now()
WHERE id = $1
RETURNING id
"""

#: Shared by `set_state` and `finish_run` — the latter raises the report flag
#: inside the run-closing transaction, so the two must speak the same SQL.
_UPSERT_STATE = """\
INSERT INTO state (key, value, reason, changed_by)
VALUES ($1, $2, $3, $4)
ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value,
reason = EXCLUDED.reason, changed_by = EXCLUDED.changed_by,
changed_at = now()
"""


class SelfhealStore:
    """Writes to the selfheal DB; the only module that INSERTs into it."""

    __slots__ = ("_pool",)

    _pool: asyncpg.Pool

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def upsert_artifact(self, seed: ArtifactSeed) -> int:
        """Insert or refresh the passport, preserving usage counters."""
        artifact_id: int = await self._pool.fetchval(
            _UPSERT_ARTIFACT,
            sanitize_for_db(seed.path),
            seed.world.value,
            seed.kind.value,
            _clean(seed.category),
            _clean(seed.subject),
            None if seed.rot_speed is None else seed.rot_speed.value,
            _clean(seed.verified_version),
            seed.verified_at,
            seed.has_guard,
            seed.has_battery,
            seed.importance.value,
            _clean_meta(seed.meta),
            _clean(seed.parent_path),
        )
        return artifact_id

    async def stamp_passport(
        self,
        path: str,
        *,
        verified_version: str,
        verified_at: datetime,
        truth_sources: Sequence[str],
    ) -> bool:
        """Stamp one artifact's passport; False when no live row owns `path`.

        The ONLY way a passport is written outside the seeder. Audits are
        unprivileged readers of foreign text (live vendor docs), so their
        verdict arrives as data and lands here, at the sanitize choke point —
        `truth_sources` most of all, since those strings are URLs the audit
        copied out of a third-party page (D29-C2).

        A passport asserts "this artifact was true on this date", so it is
        stamped ONLY for an audit that came back clean; a skill with known
        stale claims stays passport-less and keeps counting in
        `passport_missing`, and its corrections ride their own repair rows
        (owner 2026-08-04). Stamping it anyway would restart the rot clock on
        an artifact we already know is wrong, and the checker would then say
        nothing about it for a whole TTL.
        """
        stamped: int | None = await self._pool.fetchval(
            _STAMP_PASSPORT,
            sanitize_for_db(path),
            sanitize_for_db(verified_version),
            verified_at,
            # A list, never a pre-dumped string: both pools register a jsonb
            # codec (db/pool.py, tests conftest), so a string would land as a
            # JSON string instead of the array the column is read as.
            [sanitize_for_db(source) for source in truth_sources],
        )
        return stamped is not None

    async def insert_repair_seed(self, seed: RepairSeed) -> int | None:
        """Insert a queued repair; None when its seed_key already exists."""
        meta: dict[str, object] = dict(seed.meta) | {"seed_key": seed.seed_key}
        artifact_id: int | None = None
        if seed.artifact_path is not None:
            artifact_id = await self._pool.fetchval(
                "SELECT id FROM artifacts WHERE path = $1 AND invalid_at IS NULL",
                sanitize_for_db(seed.artifact_path),
            )
            if artifact_id is None:
                meta["unresolved_path"] = seed.artifact_path
        try:
            repair_id: int = await self._pool.fetchval(
                _INSERT_REPAIR,
                artifact_id,
                seed.found_by.value,
                sanitize_for_db(seed.repair_class),
                seed.provenance.value,
                sanitize_for_db(seed.red_evidence),
                seed.status.value,
                _clean(seed.probe),
                _clean_meta(meta),
                _clean(seed.action),
            )
        except asyncpg.UniqueViolationError:
            return None
        return repair_id

    async def refresh_repair_seed(
        self,
        *,
        seed_key: str,
        red_evidence: str,
        meta_patch: dict[str, object],
    ) -> bool:
        """Refresh a still-pending seed in place (e.g. a drift count moved).

        Only `proposal` rows refresh: a retired/reviewed seed stays as the
        owner left it, and its surviving seed_key keeps re-inserts out.
        """
        row_id: int | None = await self._pool.fetchval(
            "UPDATE repairs SET red_evidence = $2, meta = meta || $3, "
            "updated_at = now() "
            "WHERE meta ->> 'seed_key' = $1 AND status = 'proposal' RETURNING id",
            seed_key,
            sanitize_for_db(red_evidence),
            _clean_meta(meta_patch),
        )
        return row_id is not None

    async def resolve_repair_seed(self, *, seed_key: str, action: str) -> bool:
        """Close a seed's proposal row after the machine itself resolved it.

        The applied-and-validated auto-update IS the fix, so the row moves
        to `fixed` (it is then counted as UNREPORTED until the chat report
        stamps `meta.reported_at`, like any other machine fix) instead of
        lingering as a stale proposal.
        """
        row_id: int | None = await self._pool.fetchval(
            "UPDATE repairs SET status = 'fixed', action = $2, "
            "resolved_by = 'machine', updated_at = now() "
            "WHERE meta ->> 'seed_key' = $1 AND status = 'proposal' RETURNING id",
            seed_key,
            sanitize_for_db(action),
        )
        return row_id is not None

    async def insert_metric(
        self,
        *,
        scope: str,
        name: str,
        value: float | None,
        recorded_at: datetime,
        meta: dict[str, object],
    ) -> None:
        """Record one metric point (UTC `recorded_at`, design D25)."""
        await self._pool.execute(
            "INSERT INTO metrics (recorded_at, scope, name, value, meta) "
            "VALUES ($1, $2, $3, $4, $5)",
            recorded_at,
            sanitize_for_db(scope),
            sanitize_for_db(name),
            value,
            _clean_meta(meta),
        )

    async def delete_metrics_by_source(self, source: str) -> int:
        """Drop every metric row carrying `meta->>'source' = source`."""
        status = await self._pool.execute(
            "DELETE FROM metrics WHERE meta ->> 'source' = $1",
            sanitize_for_db(source),
        )
        return int(status.split()[-1])

    async def set_state(
        self, key: str, value: str, *, reason: str, changed_by: str
    ) -> None:
        """Upsert one machine-state row (doors, breaker counters, …)."""
        await self._pool.execute(
            _UPSERT_STATE,
            sanitize_for_db(key),
            sanitize_for_db(value),
            sanitize_for_db(reason),
            sanitize_for_db(changed_by),
        )

    async def clear_state(self, key: str) -> None:
        """Delete one machine-state row — an ABSENT key is a real value.

        The retry stamp reads "no retry is armed" from the key's absence, so
        writing an empty string would be a second, silently different answer.
        """
        await self._pool.execute(
            "DELETE FROM state WHERE key = $1", sanitize_for_db(key)
        )

    async def get_state(self, key: str) -> str | None:
        """Read one machine-state value; None when the key is unset."""
        value: str | None = await self._pool.fetchval(
            "SELECT value FROM state WHERE key = $1", sanitize_for_db(key)
        )
        return value

    async def insert_run(
        self, *, run_type: str, triggered_by: str, pid: int | None = None
    ) -> int:
        """Open a run row (status defaults to 'running') and return its id.

        The row carries the OS process that owns it plus a first heartbeat:
        that pair is what the startup janitor reaps a dead run by (design
        ee25a8030 §4.4). The
        `pid` argument defaults to this process — a caller only passes one to
        model a foreign run.
        """
        run_id: int = await self._pool.fetchval(
            "INSERT INTO runs (run_type, triggered_by, pid, heartbeat_at) "
            "VALUES ($1, $2, $3, now()) RETURNING id",
            sanitize_for_db(run_type),
            sanitize_for_db(triggered_by),
            os.getpid() if pid is None else pid,
        )
        return run_id

    async def beat_run(self, run_id: int) -> None:
        """Stamp the run's heartbeat — 'this process is still alive'."""
        await self._pool.execute(
            "UPDATE runs SET heartbeat_at = now() WHERE id = $1", run_id
        )

    async def finish_run(self, run_id: int, result: RunResult) -> None:
        """Close a run with its honest remainder (D22: planned/done/skipped).

        Raising the report flag is part of CLOSING the run — same call, ONE
        transaction (the mark_report_shown twin, design G4): a crash between
        the two writes would otherwise leave a pending report pointing at a
        run that never finished.
        """
        async with self._pool.acquire() as conn, conn.transaction():
            if result.report_pending:
                await conn.execute(
                    _UPSERT_STATE,
                    sanitize_for_db(REPORT_PENDING_KEY),
                    sanitize_for_db(str(run_id)),
                    sanitize_for_db(
                        "the run attempted work; its report has not been shown"
                    ),
                    sanitize_for_db(f"run-{run_id}"),
                )
            await conn.execute(
                "UPDATE runs SET finished_at = now(), status = $2, planned = $3, "
                "done = $4, skipped = $5, limit_hit = $6, tokens = $7, "
                "cost_usd = $8, meta = meta || $9 WHERE id = $1",
                run_id,
                sanitize_for_db(result.status),
                result.planned,
                result.done,
                result.skipped,
                _clean(result.limit_hit),
                result.tokens,
                result.cost_usd,
                _clean_meta(result.meta),
            )

    async def record_attempt_result(
        self, repair_id: int, result: AttemptResult
    ) -> None:
        """Record one fixer+verifier attempt outcome on a repair row."""
        await self._pool.execute(
            "UPDATE repairs SET attempts = $2, status = $3, verdict = $4, "
            "verifier_model = $5, green_tier = $6, commit_sha = $7, "
            "result_summary = $8, tokens = $9, cost_usd = $10, run_id = $11, "
            "provisional_until_uses = $12, "
            # The ACTOR axis (010): a landed fix through this path is the
            # machine's own; any other status claims no actor.
            "resolved_by = CASE WHEN $3 = 'fixed' THEN 'machine' "
            "ELSE resolved_by END, "
            "updated_at = now() WHERE id = $1",
            repair_id,
            result.attempts,
            sanitize_for_db(result.status),
            _clean(result.verdict),
            _clean(result.verifier_model),
            _clean(result.green_tier),
            _clean(result.commit_sha),
            _clean(result.result_summary),
            result.tokens,
            result.cost_usd,
            result.run_id,
            result.provisional_until_uses,
        )

    async def close_repair(
        self,
        repair_id: int,
        *,
        label: CloseLabel,
        reason: str,
        resolved_by: str | None = None,
    ) -> None:
        """Retire a row TERMINALLY, with the why on the row itself.

        Both the label and a non-empty reason are mandatory (migration 003
        CHECKs them): a bare label repeats the `owner_reviewed` graveyard in
        miniature — these rows have no browsing UI, so the row IS the record.
        `resolved_by` is the ACTOR axis (010) — 'human' for a hand fix,
        None when nobody fixed anything (became_task / rejected / obsolete).
        """
        await self._pool.execute(
            "UPDATE repairs SET status = 'closed', close_label = $2, "
            "close_reason = $3, resolved_by = $4, updated_at = now() "
            "WHERE id = $1",
            repair_id,
            label.value,
            sanitize_for_db(reason),
            resolved_by,
        )

    async def park_repair(self, repair_id: int) -> None:
        """Move a row out of the queue WITHOUT recording an attempt.

        The third outcome every orchestrator has and this one lacked: a part
        whose predecessor will never land did not fail — it never ran. So
        `attempts` and `verdict` are untouched (a demotion would write a
        quality failure nobody observed) and only the status moves, with the
        blocking id already in meta. Airflow's `upstream_failed`, Argo's
        `Omitted` and GitHub Actions' skip are the same idea.
        """
        await self._pool.execute(
            "UPDATE repairs SET status = 'waiting', updated_at = now() "
            "WHERE id = $1 AND status = 'open'",
            repair_id,
        )

    async def equip_repair(
        self,
        repair_id: int,
        *,
        action: str,
        probe: str,
        ripe_hits: int = PROMOTION_HITS,
    ) -> bool:
        """Give a row its prescription + probe; True when the row existed.

        A `proposal` that is already RIPE (>= `ripe_hits` distinct-day hits)
        and carries an artifact is promoted to `open` in the same statement —
        equipping a ripe row IS its promotion (§4.4). A `waiting` row is
        REVIVED the same way: re-equipping a parked row returns it to `open`
        with attempts reset to 0 (run 16: a lifted row with 2 stale attempts
        was instantly re-demoted — the reset is part of the revival, never a
        separate step a caller can forget).
        """
        row_id: int | None = await self._pool.fetchval(
            _EQUIP_REPAIR,
            repair_id,
            sanitize_for_db(action),
            sanitize_for_db(probe),
            ripe_hits,
        )
        return row_id is not None

    async def bump_friction_hit(
        self,
        *,
        artifact_path: str,
        repair_class: str,
        today: date,
        evidence: str,
        window_days: int = FRICTION_WINDOW_DAYS,
    ) -> tuple[int, int] | None:
        """Count one friction hit on (artifact, class); None when no row matched.

        The read-modify-write runs inside ONE transaction with `FOR UPDATE`
        (plan C7): two sessions journaling the same friction in the same
        moment would otherwise lose a hit. Volume is a few rows a week, so
        the lock costs nothing.
        """
        async with self._pool.acquire() as conn, conn.transaction():
            row = await conn.fetchrow(
                "SELECT r.id, r.meta FROM repairs r "
                "JOIN artifacts a ON a.id = r.artifact_id "
                "WHERE a.path = $1 AND a.invalid_at IS NULL "
                "  AND r.repair_class = $2 AND r.status = 'proposal' "
                "  AND r.found_at > now() - make_interval(days => $3) "
                "ORDER BY r.found_at DESC LIMIT 1 FOR UPDATE OF r",
                sanitize_for_db(artifact_path),
                sanitize_for_db(repair_class),
                window_days,
            )
            if row is None:
                return None
            merged = merge_friction_hit(
                row["meta"] or {}, today=today, evidence=sanitize_for_db(evidence)
            )
            await conn.execute(
                "UPDATE repairs SET meta = $2, updated_at = now() WHERE id = $1",
                row["id"],
                _clean_meta(merged.meta),
            )
            return int(row["id"]), merged.hits

    async def mark_report_shown(self, run_id: int) -> int:
        """Stamp EVERY unreported row as reported, record the metric, clear the flag.

        ONE transaction, because clearing IS the stamp (design G4): a crash
        between the two halves must never leave "cleared but never shown".
        Returns how many repair rows were stamped.

        The set is every TERMINAL row nobody has reported yet — not just the
        flagged run's (design ee25a8030 §4.5). The flag names only the
        newest run, so a per-run
        stamp let every earlier run's outcome leave the owner's channel in
        silence; 71 `fixed` rows sat unreported when this shipped. A `fixed`
        row with NO run id counts too, because that is exactly what
        `session-start.sh` nags about (plan 23371372b C1), while an
        unattributed `closed` row
        (a retro rejection) is not news. `open`/`proposal` rows are still
        moving and are never stamped.

        The `jsonb_typeof` guard is a belt against five live rows whose meta a
        bad `||` turned into an ARRAY: `meta->>'reported_at'` is always NULL
        there, so without it they would be re-stamped and corrupted at every
        report (plan 23371372b C2).
        """
        async with self._pool.acquire() as conn, conn.transaction():
            row = await conn.fetchrow(
                "WITH touched AS ("
                "  UPDATE repairs SET meta = meta || "
                "    jsonb_build_object('reported_at', now()::text) "
                "  WHERE meta ->> 'reported_at' IS NULL "
                "    AND jsonb_typeof(meta) = 'object' "
                # `shadowing` is here so a mid-ladder row is REPORTABLE: every
                # stage transition clears `reported_at`, and the row must be
                # re-stampable each time it is rendered (hook-shadow §4.5).
                "    AND status IN "
                "        ('fixed','reverted','waiting','closed','decoy','shadowing') "
                "    AND (run_id IS NOT NULL OR status = 'fixed') "
                "  RETURNING id, run_id"
                ") SELECT count(*) AS stamped, "
                "       array_remove(array_agg(DISTINCT run_id), NULL) AS runs "
                "FROM touched"
            )
            assert row is not None  # count(*) always returns a row
            stamped = int(row["stamped"])
            await conn.execute(
                "INSERT INTO metrics (recorded_at, scope, name, value, meta) "
                "VALUES (now(), 'estate', 'report_shown', $1, $2)",
                float(stamped),
                # `run_id` is the FLAGGED run; `runs_covered` is what the one
                # report actually drained — the render set, on the record.
                {"run_id": str(run_id), "runs_covered": list(row["runs"] or [])},
            )
            await conn.execute("DELETE FROM state WHERE key = $1", REPORT_PENDING_KEY)
        return stamped

    async def has_live_sweep_finding(self, battery: str) -> bool:
        """A non-terminal sweep row for this battery already queues the work."""
        exists: bool = await self._pool.fetchval(
            "SELECT EXISTS(SELECT 1 FROM repairs "
            "WHERE repair_class IN ('battery_sweep_red', 'battery_sweep_manifest') "
            "AND meta ->> 'battery' = $1 "
            # `shadowing`: a sweep finding that entered the shadow lane is
            # still LIVE work on that battery (hook-shadow C15).
            "AND status IN ('open', 'proposal', 'waiting', 'shadowing'))",
            sanitize_for_db(battery),
        )
        return exists

    async def stamp_outcome(self, repair_id: int, outcome: Outcome) -> None:
        """Record whether a fixed repair held or came back (D20-6)."""
        await self._pool.execute(
            "UPDATE repairs SET outcome = $2, updated_at = now() WHERE id = $1",
            repair_id,
            sanitize_for_db(outcome),
        )

    async def merge_repair_meta(self, repair_id: int, meta: dict[str, object]) -> None:
        """Merge keys into a repair's meta, preserving the existing ones."""
        await self._pool.execute(
            "UPDATE repairs SET meta = meta || $2, updated_at = now() WHERE id = $1",
            repair_id,
            _clean_meta(meta),
        )

    async def merge_run_meta(self, run_id: int, meta: dict[str, object]) -> None:
        """Merge keys into a run's meta (the `finish_run` precedent)."""
        await self._pool.execute(
            "UPDATE runs SET meta = meta || $2 WHERE id = $1",
            run_id,
            _clean_meta(meta),
        )

    async def touch_artifact_usage(
        self, path: str, *, invocations_add: int, last_used_at: datetime
    ) -> None:
        """Add mined invocations; `last_used_at` only ever moves forward."""
        await self._pool.execute(
            "UPDATE artifacts SET invocations = invocations + $2, "
            "last_used_at = GREATEST(coalesce(last_used_at, $3), $3) "
            "WHERE path = $1 AND invalid_at IS NULL",
            sanitize_for_db(path),
            invocations_add,
            last_used_at,
        )

    async def record_package_update(  # noqa: PLR0913 — plan-pinned seam signature
        self,
        *,
        package: str,
        from_version: str | None,
        to_version: str | None,
        from_sha: str | None,
        to_sha: str | None,
        verified_by: str | None,
        outcome: PackageOutcome | None,
        run_id: int | None,
        meta: dict[str, object],
    ) -> int:
        """Record one package update attempt and its outcome (D23)."""
        update_id: int = await self._pool.fetchval(
            "INSERT INTO package_updates ("
            "package, from_version, to_version, from_sha, to_sha, verified_by, "
            "outcome, run_id, meta"
            ") VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) RETURNING id",
            sanitize_for_db(package),
            _clean(from_version),
            _clean(to_version),
            _clean(from_sha),
            _clean(to_sha),
            _clean(verified_by),
            _clean(outcome),
            run_id,
            _clean_meta(meta),
        )
        return update_id
