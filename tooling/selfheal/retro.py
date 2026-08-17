"""The deterministic half of the retro — facts only, no model (design §H).

Four jobs the machine can do from SQL and git alone, so no LLM is involved:
- STAMP OUTCOMES: did a fix hold, or did the same defect come back?
- AUTO-HOLDING: a fix nobody reverted for 30 days is holding (D20-6).
- VETO DEMOTION: a repair class the owner keeps reverting is proposed for
  demotion — a PROPOSAL only, because the rules door is the owner's (D7).
- EXPIRY DRAINS: a proposal with no hit for 90 days closes `obsolete`; a
  `waiting` row unclaimed for 90 days closes `rejected` (f5a §4.3).

The LLM half (the process-retro session) is a separate Saturday work; this
module never reads foreign text, so it needs no privilege split.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import asyncpg
import structlog

from tooling.selfheal.model import CloseLabel, FoundBy, RepairStatus
from tooling.selfheal.store import RepairSeed, SelfhealStore

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ExpirySummary:
    """What one expiry pass drained from the two parking lots."""

    obsoleted: int
    rejected: int


#: A fix nobody reverted for this long is holding (D20-6).
HOLDING_DAYS = 30

#: Two owner reverts of one class is the veto pattern worth surfacing.
VETO_REVERTS = 2

#: A proposal nobody hit again for this long has aged out (§4.4). Asymmetric
#: by design: 3 distinct-day hits to promote, one quiet quarter to close.
IDLE_PROPOSAL_DAYS = 90
#: A demoted row nobody claimed for this long is closed with its diagnosis —
#: it needs its own effort, not another automatic attempt.
UNCLAIMED_WAITING_DAYS = 90

_GIT_TIMEOUT_S = 30

#: The circuit breaker's ONE leg (`.claude/rules/selfheal.md` §Circuit
#: breaker): this many QUALITY failures inside the window close the doors on
#: the machine itself. The decoy leg and the judge canary were retired on
#: 2026-08-17 — neither ever caught the failure it was built for, and between
#: them they shut the doors three times on correct verdicts.
BREAKER_QUALITY_FAILURES_7D = 3
BREAKER_WINDOW_DAYS = 7

#: Recurrences here are the WORLD moving, not a bad repair — a restated version
#: number goes stale again on its own (the owner's fact-rot ruling 2026-08-11).
FRESHNESS_ROT_CLASSES: frozenset[str] = frozenset(
    {"skill_content_stale", "rot_ttl_expired"}
)
#: The drift class's recurrence signal is structurally unreliable BOTH ways:
#: `_RECURRENCE` matches artifact+class, so a NEW citation in the same file
#: stamps the OLD fix `recurred`, while a TRUE same-citation recurrence can
#: never re-queue at all (its seed key already exists). Drift quality failures
#: still count — through REVERTS, which are always counted.
#: `retro_cluster` joins it for a second, simpler reason (run 80): it is a
#: PROVENANCE label — «the retro merged several findings into this row» — and
#: says nothing whatever about the defect. Any second cluster ever written
#: against the same artifact therefore stamps the older one `recurred`: run
#: 80's own new clusters 973 and 901 did exactly that to repairs 258 and 733,
#: and those two bogus stamps were two thirds of a doors-closing trip.
RECURRENCE_UNRELIABLE_CLASSES: frozenset[str] = frozenset(
    {"rot_symbol_drift", "retro_cluster"}
)

#: `status='decoy'` cannot appear here: migration 005 gave a decoy its own
#: terminal status precisely so it never reads as `reverted`, and nothing has
#: planted one since 2026-08-17.
_QUALITY_FAILURES = """\
SELECT id FROM repairs
WHERE updated_at > $1::timestamptz - make_interval(days => $2::int)
  AND (status = 'reverted'
       OR (outcome = 'recurred' AND NOT (repair_class = ANY($3::text[]))))
ORDER BY id
"""


async def breaker_leg_b(
    pool: asyncpg.Pool, *, now: datetime
) -> tuple[int, tuple[int, ...]]:
    """Count + ids of the quality failures in the trailing window (design
    ee25a8030 §4.8).

    Deterministic, facts only, like the rest of this module — the breaker's
    promise stops being prose and becomes a number the conductor reads on
    every exit path.
    """
    carve_outs = sorted(FRESHNESS_ROT_CLASSES | RECURRENCE_UNRELIABLE_CLASSES)
    rows = await pool.fetch(_QUALITY_FAILURES, now, BREAKER_WINDOW_DAYS, carve_outs)
    ids = tuple(int(row["id"]) for row in rows)
    return len(ids), ids


#: Idle proposals: no hit and no touch for the whole window. `greatest`
#: because a row refreshed in place keeps its original found_at.
_IDLE_PROPOSALS = """\
SELECT id, meta FROM repairs
WHERE status = 'proposal'
  AND greatest(updated_at, found_at) < now() - make_interval(days => $1)
ORDER BY id
"""

#: Waiting rows nobody claimed: two attempts spent, then silence.
_UNCLAIMED_WAITING = """\
SELECT id, attempts FROM repairs
WHERE status = 'waiting'
  AND greatest(updated_at, found_at) < now() - make_interval(days => $1)
ORDER BY id
"""

# `status='fixed'` with no outcome yet: the population the retro judges.
_UNSTAMPED = """\
SELECT id, artifact_id, repair_class, updated_at
FROM repairs
WHERE status = 'fixed' AND outcome IS NULL
ORDER BY id
"""

# A later row about the SAME artifact and class means the defect came back.
_RECURRENCE = """\
SELECT 1 FROM repairs
WHERE id <> $1 AND artifact_id = $2 AND repair_class = $3 AND found_at > $4
LIMIT 1
"""

# Classes the owner reverted repeatedly. The machine's OWN demotion proposals
# are excluded — a rejected proposal must never feed the next one.
_VETO_CLASSES = """\
SELECT repair_class, array_agg(id ORDER BY id) AS ids
FROM repairs
WHERE status = 'reverted' AND repair_class <> 'rule_demotion_proposal'
GROUP BY repair_class
HAVING count(*) >= $1
ORDER BY repair_class
"""


@dataclass(frozen=True, slots=True)
class RetroSummary:
    """What the deterministic retro decided this pass."""

    holding: int
    recurred: int


def revert_landed(repo_root: Path, repair_id: int) -> bool:
    """True when a `Revert "fix(selfheal repair <id>…"` commit exists."""
    needle = f'Revert "fix(selfheal repair {repair_id}):'
    try:
        proc = subprocess.run(
            ["git", "log", "--fixed-strings", f"--grep={needle}", "-n", "1"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("revert_probe_failed", repair_id=repair_id, error=str(exc))
        return False
    if proc.returncode != 0:
        return False
    return bool(proc.stdout.strip())


async def stamp_outcomes(
    pool: asyncpg.Pool,
    store: SelfhealStore,
    *,
    repo_root: Path,
    now: datetime,
) -> RetroSummary:
    """Stamp every unjudged fix as holding or recurred; leave the rest alone."""
    logger.info("retro_stamps_started")
    rows = await pool.fetch(_UNSTAMPED)
    holding = 0
    recurred = 0
    for row in rows:
        came_back = revert_landed(repo_root, row["id"])
        if not came_back and row["artifact_id"] is not None:
            came_back = bool(
                await pool.fetchval(
                    _RECURRENCE,
                    row["id"],
                    row["artifact_id"],
                    row["repair_class"],
                    row["updated_at"],
                )
            )
        if came_back:
            await store.stamp_outcome(row["id"], "recurred")
            recurred += 1
            logger.info("outcome_stamped", repair_id=row["id"], outcome="recurred")
            continue
        if now - row["updated_at"] >= timedelta(days=HOLDING_DAYS):
            await store.stamp_outcome(row["id"], "holding")
            holding += 1
            logger.info("outcome_stamped", repair_id=row["id"], outcome="holding")

    logger.info("retro_stamps_completed", holding=holding, recurred=recurred)
    return RetroSummary(holding=holding, recurred=recurred)


async def demote_veto_patterns(
    pool: asyncpg.Pool, store: SelfhealStore
) -> tuple[str, ...]:
    """Propose demoting each class the owner keeps reverting (owner button)."""
    rows = await pool.fetch(_VETO_CLASSES, VETO_REVERTS)
    demoted: list[str] = []
    for row in rows:
        repair_class = row["repair_class"]
        ids = ", ".join(str(i) for i in row["ids"])
        inserted = await store.insert_repair_seed(
            RepairSeed(
                seed_key=f"veto-demote-{repair_class}",
                found_by=FoundBy.SELF_REVIEW,
                repair_class="rule_demotion_proposal",
                red_evidence=(
                    f"Repair class '{repair_class}' was reverted "
                    f"{len(row['ids'])} times (repairs {ids}) — the pattern "
                    f"itself looks wrong, not the individual fixes. Proposal: "
                    f"demote or reword the rule behind it. The OWNER decides: "
                    f"the rules door stays closed until they open it, so "
                    f"nothing here is applied automatically."
                ),
                status=RepairStatus.PROPOSAL,
                meta={"reverted_ids": list(row["ids"])},
            )
        )
        if inserted is not None:
            demoted.append(repair_class)
            logger.info("veto_pattern_demoted", repair_class=repair_class, reverted=ids)
    return tuple(demoted)


async def expire_stale_rows(
    pool: asyncpg.Pool, store: SelfhealStore, *, now: datetime
) -> ExpirySummary:
    """Drain the two parking lots — asymmetrically, each with its reason.

    Every real system pairs a trip threshold with an easier recovery and caps
    the parking lot (Sidekiq's Dead set, GitHub's warn-then-close stale bot);
    "park forever" is the flagged anti-pattern, and it is exactly how the
    `owner_reviewed` graveyard formed. The report listing IS the warn stage;
    this is the close stage. Nothing is lost: the checker and the journal
    re-find anything still live, and a recurrence reopens at N=1.
    """
    obsoleted = 0
    for row in await pool.fetch(_IDLE_PROPOSALS, IDLE_PROPOSAL_DAYS):
        hits = (row["meta"] or {}).get("hits", 0)
        await store.close_repair(
            row["id"],
            label=CloseLabel.OBSOLETE,
            reason=(
                f"no recurrence in {IDLE_PROPOSAL_DAYS}d; hits={hits}. "
                f"Re-found by the checker or the journal if still live."
            ),
        )
        obsoleted += 1

    rejected = 0
    for row in await pool.fetch(_UNCLAIMED_WAITING, UNCLAIMED_WAITING_DAYS):
        await store.close_repair(
            row["id"],
            label=CloseLabel.REJECTED,
            reason=(
                f"attempts exhausted ({row['attempts']}); unclaimed "
                f"{UNCLAIMED_WAITING_DAYS}d — needs its own effort; "
                f"re-found via checker/journal if still live."
            ),
        )
        rejected += 1

    logger.info("retro_expiry_completed", obsoleted=obsoleted, rejected=rejected)
    return ExpirySummary(obsoleted=obsoleted, rejected=rejected)
