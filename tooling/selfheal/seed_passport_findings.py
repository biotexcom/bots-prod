"""Turn the f6 pilot's parked skill findings into launchable work.

The 2026-08-04/05 pilot audited all 27 global skills by hand and filed what it
found as `proposal` rows — a `proposal` is a note, not a task: it has no
prescription and no probe, so no fixer can ever be launched on it. This script
equips them, ONE row per skill.

Per SKILL, not per finding, for two reasons that both cut the same way: two
rows on one artifact can never run in parallel (the lease), so 43 rows would
be strictly slower than 13, and each row is its own paid session, so 43 would
cost ~$45 instead of ~$13. The biggest cluster is 18 findings in ONE file,
every one the same mechanical edit.

Rerun-safe: a taken `seed_key` returns None from the store, so a second run
clusters nothing and closes nothing twice.

Rollback (documented, never automatic): reopen the members with
`UPDATE repairs SET status='proposal', close_label=NULL, close_reason=NULL
WHERE id = ANY('{…}')` — the ids are on the cluster row's
`meta.clustered_from` — then `close_repair(<cluster id>, label=OBSOLETE, …)`.
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
from pathlib import Path

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.db.pool import open_selfheal_pool
from tooling.selfheal.engine.home_estate import build_evidence_prescription
from tooling.selfheal.model import (
    CloseLabel,
    FoundBy,
    Provenance,
    RepairStatus,
)
from tooling.selfheal.store import RepairSeed, SelfhealStore

logger = structlog.get_logger(__name__)

#: The pilot's own rows, and ONLY those: rows 516/517 carry
#: `meta.trigger='doc-miss'` instead and are RECORDS of already-done hand
#: repairs, not work. Do not widen this selector.
_PARKED_FINDINGS = """\
SELECT r.id, r.red_evidence, a.path
FROM repairs r JOIN artifacts a ON a.id = r.artifact_id
WHERE r.status = 'proposal'
  AND r.repair_class = 'skill_content_stale'
  AND r.meta ->> 'phase' = 'f6'
ORDER BY a.path, r.id
"""


@dataclass(frozen=True, slots=True)
class ClusterPlan:
    """One skill's findings, as they will be (or were) queued."""

    path: str
    members: int
    ids: tuple[int, ...]
    new_repair_id: int | None = None


@dataclass(frozen=True, slots=True)
class ClusterReport:
    """What the pass did — printed either way, applied only with --apply."""

    clusters: tuple[ClusterPlan, ...] = ()
    already_clustered: tuple[str, ...] = ()


async def cluster_parked_findings(
    pool: asyncpg.Pool, store: SelfhealStore, *, apply: bool
) -> ClusterReport:
    """Group the parked f6 findings per skill and equip one row for each.

    Live-DB driven on purpose: anything a parallel session has since CLOSED
    simply drops out of the read, so this stays correct while hand-fixing
    continues alongside it.
    """
    rows = await pool.fetch(_PARKED_FINDINGS)
    by_path: dict[str, list[asyncpg.Record]] = {}
    for row in rows:
        by_path.setdefault(row["path"], []).append(row)

    clusters: list[ClusterPlan] = []
    already: list[str] = []
    for path, members in by_path.items():
        ids = tuple(int(m["id"]) for m in members)
        if not apply:
            clusters.append(ClusterPlan(path=path, members=len(ids), ids=ids))
            continue
        action, probe = build_evidence_prescription(
            [str(m["red_evidence"] or "") for m in members], artifact_path=path
        )
        new_id = await store.insert_repair_seed(
            RepairSeed(
                seed_key=f"f6-cluster-{Path(path).name}",
                found_by=FoundBy.CHECKER,
                repair_class="skill_content_stale",
                red_evidence="\n".join(str(m["red_evidence"] or "") for m in members),
                status=RepairStatus.OPEN,
                # The findings came from live vendor pages read by the pilot.
                provenance=Provenance.THIRD_PARTY_TEXT,
                artifact_path=path,
                probe=probe,
                action=action,
                meta={"clustered_from": list(ids), "phase": "f6"},
            )
        )
        if new_id is None:
            # The seed_key is taken: this skill was clustered by an earlier
            # run. Its members were closed then, so close nothing twice.
            already.append(path)
            continue
        for member in ids:
            await store.close_repair(
                member,
                label=CloseLabel.BECAME_TASK,
                reason=f"clustered into repair {new_id} by the f6 passport leg",
            )
        clusters.append(
            ClusterPlan(path=path, members=len(ids), ids=ids, new_repair_id=new_id)
        )
        logger.info(
            "parked_findings_clustered",
            path=path,
            members=len(ids),
            new_repair_id=new_id,
        )
    return ClusterReport(clusters=tuple(clusters), already_clustered=tuple(already))


def _print(report: ClusterReport, *, apply: bool) -> None:
    mode = "APPLIED" if apply else "DRY RUN (nothing written)"
    print(f"f6 parked-findings clustering — {mode}")
    if not report.clusters and not report.already_clustered:
        print("  nothing to cluster")
        return
    for cluster in report.clusters:
        target = f" -> repair {cluster.new_repair_id}" if cluster.new_repair_id else ""
        print(f"  {cluster.members:>3} findings · {cluster.path}{target}")
    for path in report.already_clustered:
        print(f"    already clustered · {path}")
    print(
        f"  total: {sum(c.members for c in report.clusters)} findings in "
        f"{len(report.clusters)} skills"
    )


async def _main() -> None:
    parser = argparse.ArgumentParser(description="cluster the f6 parked findings")
    parser.add_argument(
        "--apply", action="store_true", help="write; omit for a dry run"
    )
    args = parser.parse_args()
    setup_logging(json_logs=False)
    async with open_selfheal_pool() as pool:
        report = await cluster_parked_findings(
            pool, SelfhealStore(pool), apply=args.apply
        )
    _print(report, apply=args.apply)


if __name__ == "__main__":
    asyncio.run(_main())
