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
from hashlib import sha1
from typing import Literal, get_args

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.db.pool import open_selfheal_pool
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
) -> RepairSeed:
    """Shape one observation as a proposal row; the seed key dedups reruns."""
    if trigger not in TRIGGERS:
        raise ValueError(f"unknown trigger: {trigger}")
    digest = sha1(f"{trigger}{evidence}".encode(), usedforsecurity=False).hexdigest()
    return RepairSeed(
        seed_key=f"obs-{digest[:12]}",
        found_by=FoundBy.SELF_REVIEW,
        repair_class=repair_class or trigger,
        red_evidence=evidence,
        status=RepairStatus.PROPOSAL,
        artifact_path=artifact,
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
    return parser.parse_args(argv)


async def _main() -> None:
    args = _parse_args()
    setup_logging(json_logs=False)
    seed = build_seed(
        trigger=args.trigger,
        evidence=args.evidence,
        artifact=args.artifact,
        repair_class=args.repair_class,
    )
    async with open_selfheal_pool() as pool:
        await run_selfheal_migrations(pool)
        repair_id = await journal(pool, seed)
    if repair_id is None:
        print("duplicate observation - already journaled")
    else:
        print(f"observation journaled: repair {repair_id}")


if __name__ == "__main__":
    asyncio.run(_main())
