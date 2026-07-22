"""The deterministic half of the retro — facts only, no model (design §H).

Three jobs the machine can do from SQL and git alone, so no LLM is involved:
- STAMP OUTCOMES: did a fix hold, or did the same defect come back?
- AUTO-HOLDING: a fix nobody reverted for 30 days is holding (D20-6).
- VETO DEMOTION: a repair class the owner keeps reverting is proposed for
  demotion — a PROPOSAL only, because the rules door is the owner's (D7).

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

from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.store import RepairSeed, SelfhealStore

logger = structlog.get_logger(__name__)

#: A fix nobody reverted for this long is holding (D20-6).
HOLDING_DAYS = 30

#: Two owner reverts of one class is the veto pattern worth surfacing.
VETO_REVERTS = 2

_GIT_TIMEOUT_S = 30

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
    veto_demotions: int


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
    return RetroSummary(holding=holding, recurred=recurred, veto_demotions=0)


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
