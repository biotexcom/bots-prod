"""The rot checker — principle 8 made mechanical (design §H).

Two ways an artifact rots, both detected without reading its meaning:
- SYMBOL DRIFT: it cites a repo path that no longer exists (a LIE, principle 1);
- TTL EXPIRY: its passport is older than its rot clock.

Every finding carries the probe that will re-prove it (C3): drift gets a
`cmd:` fact probe, TTL a `text:` model-opinion probe. Newborn artifacts get a
14-day grace, and an artifact somebody is already repairing is left alone
(the M2 lease). Reads query the pool directly; writes go through the store.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from hashlib import sha1
from pathlib import Path
from typing import Literal

import asyncpg
import structlog

from tooling.selfheal.engine.home_estate import passport_audit_seed
from tooling.selfheal.engine.repair_queue import is_home_skill
from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.store import RepairSeed, SelfhealStore

logger = structlog.get_logger(__name__)

#: The artifacts.rot_speed CHECK set, mirrored (repo norm: never a bare str).
RotSpeedName = Literal["fast", "medium", "slow"]

#: Engineering defaults when an artifact carries no explicit `rot_ttl_days`
#: (owner numbers are frozen elsewhere — these are ф4 engineering picks).
DEFAULT_TTL_DAYS: dict[RotSpeedName, int] = {"fast": 30, "medium": 90, "slow": 180}

#: A freshly seeded artifact is not rotten yet, whatever its citations say.
GRACE_DAYS = 14

# A repo citation: one of the real top-level dirs, then a path with a known
# source/doc extension. The lookbehind keeps `thai/x.py` and `http://a/b.py`
# from producing phantom citations.
_CITATION = re.compile(
    r"(?<![\w./-])"
    r"(?:\.claude|ai|apps|libs|tests|tooling|scripts|docs|db)"
    r"/[\w./-]+\.(?:py|md|sh|sql|json|toml|yaml)"
    # …and the extension must END there. Without this boundary the alternation
    # matched a PREFIX of a longer extension and invented a file: `.sh` inside
    # `.claude/approved-config.sha256` (repair 550 — two fixer attempts died
    # against a prescription to fix a citation that was always correct).
    # Sentence punctuation still ends a citation cleanly: `.` and a backtick
    # are not word characters.
    r"(?![\w])"
)

_LIVE_ARTIFACTS = """\
SELECT id, path, kind, rot_speed, rot_ttl_days, verified_at, valid_from
FROM artifacts
WHERE invalid_at IS NULL AND kind NOT IN ('package', 'memory')
ORDER BY id
"""

# The lease: `open` and `waiting` are unfinished work ON that artifact, so a
# new rot row would only add noise. `proposal` rows sit in the owner's queue
# and never block detection. `shadowing` joins them: a hook mid-ladder is
# unfinished work on that artifact for the ~2 weeks the ladder runs, and a rot
# row would double-queue it every Saturday (selfheal-hook-shadow §4.9).
_LEASED_ARTIFACT_IDS = """\
SELECT DISTINCT artifact_id FROM repairs
WHERE artifact_id IS NOT NULL AND status IN ('open', 'waiting', 'shadowing')
"""


@dataclass(frozen=True, slots=True)
class ArtifactRow:
    """The columns the checker needs from one live artifact row."""

    artifact_id: int
    path: str
    rot_speed: RotSpeedName | None
    rot_ttl_days: int | None
    verified_at: datetime | None
    valid_from: datetime
    #: Needed to tell a HOME skill (absolute path, vendor-doc truth) from a
    #: repo one, whose truth is our own transcripts.
    kind: str | None = None


def _passport_seed(path: str, *, today: date) -> RepairSeed:
    """The weekly audit row for one unpassported home skill.

    The seed key carries the ISO WEEK so the row can RECUR after a terminal
    close — a skill audited in week 30 and closed is asked again in week 31 —
    while inside one week the key itself prevents a duplicate. Re-queueing is
    throttled for free by the lease skip: a skill whose findings row is still
    open is never re-audited.

    The row's SHAPE comes from `home_estate.passport_audit_seed`, the same
    one the manual CLI uses, so an owner-run audit lands in the same ledger.
    """
    year, week, _ = today.isocalendar()
    return passport_audit_seed(
        path, seed_key=f"checker-passport-{path}-{year}W{week:02d}"
    )


@dataclass(frozen=True, slots=True)
class RotFinding:
    """One rot detection, already carrying the probe that re-proves it."""

    artifact_id: int
    path: str
    reason: Literal["ttl_expired", "symbol_drift"]
    detail: str
    probe: str
    #: The PRESCRIPTION the queued row carries — what to DO about the rot.
    action: str
    seed_key: str


@dataclass(frozen=True, slots=True)
class CheckerSummary:
    """What one checker pass saw — the honest remainder included."""

    findings: int
    skipped_leased: int
    passport_missing: int


def cited_paths(text: str) -> tuple[str, ...]:
    """Every repo path the text cites, deduplicated and sorted."""
    return tuple(sorted(set(_CITATION.findall(text))))


def _artifact_text(path: str, repo_root: Path) -> str | None:
    """Read an artifact's text — a skill DIRECTORY speaks through SKILL.md."""
    target = repo_root / path
    if target.is_dir():
        target = target / "SKILL.md"
    try:
        return target.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        # An unreadable artifact would otherwise skip citation scanning
        # forever with no trace — the checker is the only thing watching it.
        logger.warning("artifact_text_unreadable", path=path, error=str(exc))
        return None


def _rot_speed(raw: object) -> RotSpeedName | None:
    """Narrow the DB text to the closed set; anything else reads as unset."""
    return raw if raw in DEFAULT_TTL_DAYS else None  # type: ignore[return-value]


def _ttl_days(row: ArtifactRow) -> int | None:
    """The artifact's rot clock; None when it declares no speed at all."""
    if row.rot_ttl_days is not None:
        return row.rot_ttl_days
    if row.rot_speed is None:
        return None
    return DEFAULT_TTL_DAYS[row.rot_speed]


def scan_artifact(
    row: ArtifactRow, repo_root: Path, today: date
) -> tuple[RotFinding, ...]:
    """Pure scan of one artifact — no DB, no clock of its own."""
    if (today - row.valid_from.date()).days < GRACE_DAYS:
        return ()

    findings: list[RotFinding] = []
    text = None if row.path.startswith("/") else _artifact_text(row.path, repo_root)
    if text is not None:
        for cited in cited_paths(text):
            if (repo_root / cited).exists():
                continue
            digest = sha1(cited.encode(), usedforsecurity=False).hexdigest()[:8]
            findings.append(
                RotFinding(
                    artifact_id=row.artifact_id,
                    path=row.path,
                    reason="symbol_drift",
                    detail=(
                        f"{row.path} cites {cited}, which no longer exists on "
                        f"disk. Either the citation is stale (repoint or drop "
                        f"it) or the file was lost."
                    ),
                    probe=(
                        f"cmd: test -e '{cited}' || ! grep -qF '{cited}' '{row.path}'"
                    ),
                    action=(
                        f"Repoint or drop the stale citation `{cited}` in "
                        f"{row.path}; if the target moved, cite its new path."
                    ),
                    seed_key=f"checker-drift-{row.path}-{digest}",
                )
            )

    ttl = _ttl_days(row)
    if row.verified_at is not None and ttl is not None:
        verified = row.verified_at.date()
        age = (today - verified).days
        if age > ttl:
            findings.append(
                RotFinding(
                    artifact_id=row.artifact_id,
                    path=row.path,
                    reason="ttl_expired",
                    detail=(
                        f"{row.path} was last verified {verified.isoformat()} "
                        f"({age} days ago), past its {ttl}-day rot clock."
                    ),
                    probe=(
                        f"text: passport of {row.path} expired (verified "
                        f"{verified.isoformat()}, ttl {ttl}d): re-verify against "
                        f"its truth sources and restamp verified_version/"
                        f"verified_at"
                    ),
                    action=(
                        f"Re-verify {row.path} against its truth sources, then "
                        f"restamp verified_version/verified_at."
                    ),
                    seed_key=f"checker-ttl-{row.path}-{verified.isoformat()}",
                )
            )
    return tuple(findings)


async def run_checker(
    pool: asyncpg.Pool,
    store: SelfhealStore,
    *,
    repo_root: Path,
    run_id: int,
    today: date,
) -> CheckerSummary:
    """Scan every live artifact, queue what rotted, count what has no passport."""
    logger.info("checker_started", run_id=run_id)
    rows = await pool.fetch(_LIVE_ARTIFACTS)
    leased = {r["artifact_id"] for r in await pool.fetch(_LEASED_ARTIFACT_IDS)}
    # Machine time is UTC end-to-end (D25); the pass is stamped at its date.
    now = datetime.combine(today, datetime.min.time(), tzinfo=UTC)

    findings = 0
    skipped_leased = 0
    passport_missing = 0
    for record in rows:
        row = ArtifactRow(
            artifact_id=record["id"],
            path=record["path"],
            rot_speed=_rot_speed(record["rot_speed"]),
            rot_ttl_days=record["rot_ttl_days"],
            verified_at=record["verified_at"],
            valid_from=record["valid_from"],
            kind=record["kind"],
        )
        if row.verified_at is None:
            passport_missing += 1
        if row.artifact_id in leased:
            skipped_leased += 1
            continue

        # An unpassported artifact is never TTL-checked, so a home skill
        # without one is invisible to this checker FOREVER. Queue the audit
        # that gives it a passport (or finds out why it cannot have one). The
        # lease skip above is what stops it recurring while that work is open.
        if (
            row.verified_at is None
            and is_home_skill(row.kind, row.path)
            and await store.insert_repair_seed(_passport_seed(row.path, today=today))
        ):
            findings += 1
            logger.info("passport_audit_queued", run_id=run_id, path=row.path)

        ttl = _ttl_days(row)
        if row.verified_at is not None and ttl:
            age = (today - row.verified_at.date()).days
            await store.insert_metric(
                scope="artifact",
                name="rot_score",
                value=age / ttl,
                recorded_at=now,
                meta={"source": "checker", "path": row.path, "run_id": run_id},
            )

        for finding in scan_artifact(row, repo_root, today):
            inserted = await store.insert_repair_seed(
                RepairSeed(
                    seed_key=finding.seed_key,
                    found_by=FoundBy.CHECKER,
                    repair_class=f"rot_{finding.reason}",
                    red_evidence=finding.detail,
                    status=RepairStatus.OPEN,
                    artifact_path=finding.path,
                    probe=finding.probe,
                    action=finding.action,
                    meta={"run_id": run_id, "reason": finding.reason},
                )
            )
            if inserted is None:
                continue
            findings += 1
            logger.info(
                "rot_finding_recorded",
                run_id=run_id,
                path=finding.path,
                reason=finding.reason,
                repair_id=inserted,
            )

    await store.insert_metric(
        scope="estate",
        name="passport_missing",
        value=passport_missing,
        recorded_at=now,
        meta={"source": "checker", "run_id": run_id},
    )
    logger.info(
        "checker_completed",
        run_id=run_id,
        findings=findings,
        skipped_leased=skipped_leased,
        passport_missing=passport_missing,
    )
    return CheckerSummary(
        findings=findings,
        skipped_leased=skipped_leased,
        passport_missing=passport_missing,
    )


#: A run whose report nobody rendered for this long re-escalates itself.
UNREPORTED_RUN_DAYS = 7

_UNREPORTED_RUNS = """\
SELECT r.id, (r.finished_at IS NULL) AS never_finished FROM runs r
WHERE ((r.finished_at IS NOT NULL
        AND r.finished_at < $1::timestamptz - make_interval(days => $2::int))
    OR (r.finished_at IS NULL
        AND r.started_at < $1::timestamptz - make_interval(days => $2::int)))
  AND NOT EXISTS (
      SELECT 1 FROM metrics m
      WHERE m.name = 'report_shown' AND m.meta ->> 'run_id' = r.id::text)
ORDER BY r.id
"""


def _report_probe(stale_run: int) -> str:
    """The re-verification probe, `bash -n`-clean.

    Nested double quotes inside `$( )` are their own quoting context and MUST
    NOT be backslash-escaped — the escaped form breaks the shell's paren
    matching, and a probe no shell can parse recirculates forever.
    """
    return (
        f'cmd: test "$(psql -d selfheal -tAc "SELECT count(*) FROM '
        f"metrics WHERE name='report_shown' AND "
        f"meta->>'run_id'='{stale_run}'\")\" = 1"
    )


async def find_unreported_runs(
    pool: asyncpg.Pool,
    store: SelfhealStore,
    *,
    run_id: int,
    now: datetime,
    days: int = UNREPORTED_RUN_DAYS,
) -> int:
    """Queue a repair for every run whose report was never rendered.

    PagerDuty's law: an ack must never permanently silence an unresolved
    thing. The report flag can be cleared only by the store call that also
    stamps `report_shown`, so a MISSING metric means the report genuinely
    never happened — and a skipped report becomes a repair the machine queues
    against itself (S4).
    """
    opened = 0
    for row in await pool.fetch(_UNREPORTED_RUNS, now, days):
        stale_run = row["id"]
        if row["never_finished"]:
            evidence = (
                f"Run {stale_run} started more than {days} days ago and never "
                f"finished — the close-out crashed or the process died, so its "
                f"outcome never reached the owner."
            )
            action = (
                f"Investigate why run {stale_run} never closed (journalctl), "
                f"close the row by hand (status='failed', finished_at=now()), "
                f"then render whatever report its repair rows support."
            )
        else:
            evidence = (
                f"Run {stale_run} finished more than {days} days ago and no "
                f"`report_shown` metric exists for it, so its outcome never "
                f"reached the owner. The chat report is his only channel."
            )
            action = (
                f"Render the pending report for run {stale_run} per "
                f"selfheal.md §Report, then call mark_report_shown({stale_run})."
            )
        inserted = await store.insert_repair_seed(
            RepairSeed(
                seed_key=f"unreported-run-{stale_run}",
                found_by=FoundBy.CHECKER,
                repair_class="report_missing",
                red_evidence=evidence,
                status=RepairStatus.OPEN,
                artifact_path=".claude/rules/selfheal.md",
                probe=_report_probe(stale_run),
                action=action,
                meta={"run_id": run_id, "unreported_run": stale_run},
            )
        )
        if inserted is not None:
            opened += 1
            logger.info(
                "unreported_run_queued", run_id=run_id, unreported_run=stale_run
            )
    return opened
