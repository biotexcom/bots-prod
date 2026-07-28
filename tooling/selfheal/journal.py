"""Journal one process observation into the selfheal DB (design §I).

The home of every observation a session notices while working — it replaced
the markdown accumulator at ф4 (git log is that file's archive), so the row
lands where the Saturday run can read it. Writes go through `SelfhealStore`,
never raw SQL: the sanitize choke point (D29-C2) owns every text value.

Run: uv run python -m tooling.selfheal.journal --trigger rule-gap \
        --evidence "..." [--artifact <path>] [--class <slug>]
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import UTC, datetime
from hashlib import sha1
from typing import Literal, get_args

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.db.pool import open_selfheal_pool

# Re-exported: journal.py stays the documented home of this vocabulary,
# while the pure half lives one layer down so store.py can import it too.
from tooling.selfheal.journal_meta import (
    FRICTION_WINDOW_DAYS,
    PROMOTION_HITS,
    FrictionMerge,
    merge_friction_hit,
)
from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.store import RepairSeed, SelfhealStore

logger = structlog.get_logger(__name__)

Trigger = Literal[
    "rule-unclear",
    "rule-gap",
    "rule-conflict",
    "gate-friction",
    "third-repeat",
    "plan-blindspot",
    "owner-correction",
    "doc-miss",
    "out-of-scope-idea",
]

#: The nine accumulator triggers, in the order the dead .md listed them.
TRIGGERS: tuple[Trigger, ...] = get_args(Trigger)

__all__ = [
    "FRICTION_WINDOW_DAYS",
    "PROMOTION_HITS",
    "TRIGGERS",
    "FrictionMerge",
    "build_seed",
    "journal",
    "merge_friction_hit",
]

_TRIGGER_HELP = {
    "rule-unclear": "re-read a rule/skill twice because its wording is ambiguous",
    "rule-gap": "did something no rule covers (had to invent an approach)",
    "rule-conflict": "two rules contradict each other, or a rule contradicts code",
    "gate-friction": "a hook/gate blocked legitimate work or needed a workaround",
    "third-repeat": "writing the same boilerplate a 3rd time (extraction candidate)",
    "plan-blindspot": "a test/check failed where the plan predicted nothing",
    "owner-correction": "the owner corrected the session (ALWAYS an entry)",
    "doc-miss": "searched >2 min for something a doc/spec should have stated",
    "out-of-scope-idea": "a better approach outside the current scope",
}


def build_seed(
    *,
    trigger: Trigger,
    evidence: str,
    artifact: str | None,
    repair_class: str | None,
    action: str | None = None,
    probe: str | None = None,
    open_lane: bool = False,
) -> RepairSeed:
    """Shape one observation; the seed key dedups reruns.

    Two lanes (§4.4): the default FRICTION lane files a `proposal` that a
    third distinct-day hit can promote, while `open_lane` (unambiguous
    breakage — a rule naming a file that does not exist, a guard passing what
    it must block) files launchable work straight away. One hit is enough
    there; the DB CHECK is the real gate on whether it is truly launchable.
    """
    if trigger not in TRIGGERS:
        raise ValueError(f"unknown trigger: {trigger}")
    digest = sha1(f"{trigger}{evidence}".encode(), usedforsecurity=False).hexdigest()
    return RepairSeed(
        seed_key=f"obs-{digest[:12]}",
        found_by=FoundBy.SELF_REVIEW,
        repair_class=repair_class or trigger,
        red_evidence=evidence,
        status=RepairStatus.OPEN if open_lane else RepairStatus.PROPOSAL,
        artifact_path=artifact,
        probe=probe,
        action=action,
        meta={"trigger": trigger},
    )


async def journal(pool: asyncpg.Pool, seed: RepairSeed) -> int | None:
    """Write the observation; None when the same one is already journaled."""
    repair_id = await SelfhealStore(pool).insert_repair_seed(seed)
    logger.info(
        "observation_journaled",
        trigger=seed.meta.get("trigger"),
        repair_id=repair_id,
        duplicate=repair_id is None,
    )
    return repair_id


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m tooling.selfheal.journal",
        description="Journal one process observation into the selfheal DB.",
        epilog="triggers: "
        + " · ".join(f"{name} = {why}" for name, why in _TRIGGER_HELP.items()),
    )
    parser.add_argument("--trigger", required=True, choices=TRIGGERS)
    parser.add_argument("--evidence", required=True, help="self-contained evidence")
    parser.add_argument("--artifact", default=None, help="path of the broken artifact")
    parser.add_argument(
        "--class", dest="repair_class", default=None, help="repair class slug"
    )
    parser.add_argument(
        "--action", default=None, help="the PRESCRIPTION — what to do about it"
    )
    parser.add_argument(
        "--probe", default=None, help="how to re-prove it: 'cmd: …' or 'text: …'"
    )
    parser.add_argument(
        "--open",
        dest="open_lane",
        action="store_true",
        help="unambiguous breakage: file it as launchable work, not an "
        "observation (requires --action, --probe and --artifact)",
    )
    args = parser.parse_args(argv)
    if args.open_lane and not (args.action and args.probe and args.artifact):
        parser.error("--open requires --action, --probe and --artifact")
    return args


async def _main() -> None:
    args = _parse_args()
    setup_logging(json_logs=False)
    seed = build_seed(
        trigger=args.trigger,
        evidence=args.evidence,
        artifact=args.artifact,
        repair_class=args.repair_class,
        action=args.action,
        probe=args.probe,
        open_lane=args.open_lane,
    )
    async with open_selfheal_pool() as pool:
        await run_selfheal_migrations(pool)
        store = SelfhealStore(pool)
        # Machine time is UTC end-to-end (D25).
        today = datetime.now(UTC).date()
        bumped = None
        if not args.open_lane and args.artifact is not None:
            bumped = await store.bump_friction_hit(
                artifact_path=args.artifact,
                repair_class=seed.repair_class,
                today=today,
                evidence=args.evidence,
            )
        if bumped is not None:
            hit_repair_id, hits = bumped
            promoted = await _promote_if_ripe(store, pool, hit_repair_id, hits)
            print(
                f"friction hit recorded on repair {hit_repair_id}: {hits} "
                f"distinct day(s)" + (" — PROMOTED to open" if promoted else "")
            )
            return
        repair_id = await journal(pool, seed)
    if repair_id is None:
        print("duplicate observation - already journaled")
    else:
        print(f"observation journaled: repair {repair_id}")


async def _promote_if_ripe(
    store: SelfhealStore, pool: asyncpg.Pool, repair_id: int, hits: int
) -> bool:
    """A ripe row promotes only when it is EQUIPPED; otherwise it is reported."""
    if hits < PROMOTION_HITS:
        return False
    row = await pool.fetchrow(
        "SELECT action, probe, artifact_id FROM repairs WHERE id = $1", repair_id
    )
    if row is None or not (row["action"] and row["probe"] and row["artifact_id"]):
        logger.info("friction_ripe_unequipped", repair_id=repair_id, hits=hits)
        return False
    await store.equip_repair(
        repair_id, action=row["action"], probe=row["probe"], ripe_hits=PROMOTION_HITS
    )
    logger.info("friction_promoted", repair_id=repair_id, hits=hits)
    return True


if __name__ == "__main__":
    asyncio.run(_main())
