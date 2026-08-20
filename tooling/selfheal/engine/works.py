"""The Saturday works leg (ф4) — the three LLM legs and their ingest verbs.

Extracted from `conductor.py` to keep the runtime module readable — NOT to
satisfy the repo's 1000-line cap, which `tooling/dry/size_ratchet.py` enforces
over `apps/` and `libs/` only and never measures this package (conductor.py is
well past it). Nothing here decides anything: the works are unprivileged
readers of foreign text, and the conductor still holds every DB right and
moves their sanitized output mechanically (C2 split).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Protocol

import asyncpg
import structlog

from tooling.selfheal.engine.claude_proc import run_claude
from tooling.selfheal.engine.launchers import (
    Launch,
    RefusedItem,
    build_checkup_launch,
    build_mock_sync_launch,
    build_reask_launch,
    build_retro_launch,
    parse_json_result,
)
from tooling.selfheal.engine.repair_queue import (
    fetch_artifact_registry,
    probe_is_hermetic,
)
from tooling.selfheal.journal_meta import PROMOTION_HITS
from tooling.selfheal.model import CloseLabel, FoundBy, RepairStatus
from tooling.selfheal.store import RepairSeed, SelfhealStore

if TYPE_CHECKING:  # conductor imports THIS module — the arrow points one way.
    from tooling.selfheal.engine.conductor import ConductorConfig, _Tally

logger = structlog.get_logger(__name__)


class RetroStore(Protocol):
    """The four writes the retro verbs need — narrow, so tests need no DB."""

    async def equip_repair(
        self,
        repair_id: int,
        *,
        action: str,
        probe: str,
        ripe_hits: int = PROMOTION_HITS,
    ) -> bool: ...

    async def close_repair(
        self, repair_id: int, *, label: CloseLabel, reason: str
    ) -> None: ...

    async def insert_repair_seed(self, seed: RepairSeed) -> int | None: ...

    async def merge_repair_meta(
        self, repair_id: int, meta: dict[str, object]
    ) -> None: ...


RetroVerb = Callable[[RetroStore, dict[str, object], int], Awaitable[bool]]

# Proposal rows the retro reasons over, and the stage medians that tell it
# where the time actually goes.
_DIGEST_ROWS = """\
SELECT id, repair_class, red_evidence FROM repairs
WHERE status = 'proposal' ORDER BY id
"""

#: Parked rows: two attempts spent, then silence. Without this section the
#: retro never saw them — a demoted row's only automatic exit was the 90-day
#: expiry (run 17 gap, journal 365). The verifier's last refusal rides along:
#: it names exactly which prescription parts were missing.
_DIGEST_PARKED = """\
SELECT id, repair_class, attempts, action, probe,
       meta ->> 'verdict_reason' AS verdict_reason
FROM repairs
WHERE status = 'waiting' ORDER BY id
"""

_DIGEST_MEDIANS = """\
SELECT meta ->> 'stage' AS stage, name,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY value) AS median
FROM metrics
WHERE scope = 'session' AND value IS NOT NULL AND meta ? 'stage'
GROUP BY 1, 2 ORDER BY 1, 2
"""

_DIGEST_MAX_ROWS = 100
_DIGEST_MAX_CHARS = 500


def build_retro_digest(
    rows: Sequence[asyncpg.Record],
    medians: Sequence[asyncpg.Record],
    parked: Sequence[asyncpg.Record] = (),
) -> str:
    """Render the retro's inputs, truncating HONESTLY (never silently)."""
    lines: list[str] = ["OBSERVATIONS (id | class | evidence):"]
    for row in rows[:_DIGEST_MAX_ROWS]:
        evidence = (row["red_evidence"] or "")[:_DIGEST_MAX_CHARS]
        lines.append(f"{row['id']} | {row['repair_class']} | {evidence}")
    if len(rows) > _DIGEST_MAX_ROWS:
        lines.append(f"... and {len(rows) - _DIGEST_MAX_ROWS} more rows")
    if not rows:
        lines.append("(none)")

    lines.append("")
    lines.append("PARKED (id | attempts | action | probe | verifier's last refusal):")
    for row in parked[:_DIGEST_MAX_ROWS]:
        action = (row["action"] or "")[:_DIGEST_MAX_CHARS]
        probe = (row["probe"] or "")[:_DIGEST_MAX_CHARS]
        refusal = (row["verdict_reason"] or "(none recorded)")[:_DIGEST_MAX_CHARS]
        lines.append(
            f"{row['id']} | {row['attempts']} | {action} | {probe} | {refusal}"
        )
    if len(parked) > _DIGEST_MAX_ROWS:
        lines.append(f"... and {len(parked) - _DIGEST_MAX_ROWS} more rows")
    if not parked:
        lines.append("(none)")

    lines.append("")
    lines.append("STAGE MEDIANS (stage | metric | median):")
    for row in medians:
        lines.append(f"{row['stage']} | {row['name']} | {row['median']}")
    if not medians:
        lines.append("(none)")
    return "\n".join(lines)


async def ingest_retro(
    store: RetroStore, items: list[dict[str, object]], run_id: int
) -> int:
    """Apply the retro's verbs — a retro either ADVANCES a row or CLOSES it.

    The old contract fed bare proposals back into the very pile the next retro
    drained, so its own output died in its own input (design E6). Three verbs
    replace it:

    - `equip`  — give an existing observation its action + probe (a row that
                 is already ripe promotes itself in the same statement);
    - `cluster`— several rows that are ONE finding become one equipped row,
                 and each member closes as `became_task` NAMING the new id;
    - `reject` — closes as `rejected` with the reason on the row.

    Everything here is foreign text, so a malformed item is warned and skipped
    (the `parse_json_result` precedent) — never a crash, never a partial
    write. The conductor stays the only writer, so every string still crosses
    the sanitize choke point.
    """
    written = 0
    for item in items:
        if not isinstance(item, dict) or len(item) != 1:
            logger.warning("retro_item_malformed", item=str(item)[:200])
            continue
        ((verb, payload),) = item.items()
        if not isinstance(payload, dict):
            logger.warning("retro_item_malformed", verb=verb)
            continue
        handler = _VERBS.get(verb)
        if handler is None:
            logger.warning("retro_verb_unknown", verb=verb)
            continue
        try:
            if await handler(store, payload, run_id):
                written += 1
        except asyncpg.CheckViolationError:
            # The DB law refused what shape-validation cannot see (e.g. an
            # artifact path no passport row resolves) — degrade the ITEM,
            # never kill the run. The refused artifact path is logged, or the
            # loss is invisible (runs 19-20: 7 refusals per run, path unknown).
            logger.warning(
                "retro_item_refused_by_db",
                verb=verb,
                artifact=str(payload.get("artifact", ""))[:200],
            )
    return written


async def _reject_equipment(
    store: RetroStore,
    event: str,
    payload: dict[str, object],
    *,
    missing: list[str],
    target_ids: list[int],
    run_id: int,
) -> bool:
    """Name WHICH fields failed and stash the FULL payload on the named row.

    Run 96 rejected the cluster equipping repair 1239 with a 200-char log
    line naming no field — the equipment was simply gone (repair 1315). The
    log now carries the diagnosis, and the first named row carries the whole
    rejected payload in its meta, so the next retro (or a human) recovers it
    instead of re-mining the week.
    """
    logger.warning(event, missing=missing, payload=str(payload)[:200])
    if target_ids:
        await store.merge_repair_meta(
            target_ids[0],
            {
                "retro_rejected_equipment": {
                    "run_id": run_id,
                    "missing": missing,
                    "payload": payload,
                }
            },
        )
    return False


async def _verb_equip(
    store: RetroStore, payload: dict[str, object], run_id: int
) -> bool:
    ids = _as_ids(payload.get("id"))
    action, probe = _as_text(payload, "action"), _as_text(payload, "probe")
    missing = [
        *([] if len(ids) == 1 else ["id"]),
        *([] if action else ["action"]),
        *([] if _probe_shaped(probe) else ["probe"]),
    ]
    if missing:
        return await _reject_equipment(
            store,
            "retro_equip_malformed",
            payload,
            missing=missing,
            target_ids=ids,
            run_id=run_id,
        )
    return await store.equip_repair(ids[0], action=action, probe=probe)


async def _verb_cluster(
    store: RetroStore, payload: dict[str, object], run_id: int
) -> bool:
    ids = _as_ids(payload.get("ids"))
    action, probe = _as_text(payload, "action"), _as_text(payload, "probe")
    artifact = _as_text(payload, "artifact")
    missing = [
        *([] if ids else ["ids"]),
        *([] if action else ["action"]),
        *([] if _probe_shaped(probe) else ["probe"]),
        # `artifact` is as mandatory as the rest: the cluster births an OPEN
        # row, and the DB law refuses an open row with no artifact link.
        *([] if artifact else ["artifact"]),
    ]
    if missing:
        return await _reject_equipment(
            store,
            "retro_cluster_malformed",
            payload,
            missing=missing,
            target_ids=ids,
            run_id=run_id,
        )
    new_id = await store.insert_repair_seed(
        RepairSeed(
            seed_key=f"retro-cluster-{run_id}-{ids[0]}",
            found_by=FoundBy.SELF_REVIEW,
            repair_class="retro_cluster",
            red_evidence=(
                f"The retro judged repairs {', '.join(str(i) for i in ids)} to be "
                f"ONE finding and equipped it as a single task."
            ),
            status=RepairStatus.OPEN,
            artifact_path=artifact,
            probe=probe,
            action=action,
            meta={"run_id": run_id, "clustered_from": ids},
        )
    )
    if new_id is None:
        logger.warning("retro_cluster_not_inserted", ids=ids)
        return False
    for member in ids:
        await store.close_repair(
            member,
            label=CloseLabel.BECAME_TASK,
            reason=f"clustered into repair {new_id} by the retro (run {run_id})",
        )
    return True


async def _verb_split(
    store: RetroStore, payload: dict[str, object], run_id: int
) -> bool:
    """One bundled row becomes N rows, one deliverable each (runs 78-80).

    The mirror of `cluster`, and the verb whose absence made the prompt's own
    SIZE rule unfollowable: it ordered splitting while the vocabulary offered
    only merging. Every multi-part work order therefore shipped whole, and
    every one failed — a per-deliverable success rate near 0.85 compounds to
    about half over four parts, which two attempts cannot recover.

    Each part carries its own action, probe and artifact, so each child is a
    lease the fixer can actually hold. The parent retires as `became_task`,
    exactly as a cluster's members do.

    The parts are also ORDERED. Run 81 split repair 972 into a behaviour half
    and a coverage half; the coverage row's own text began "executable after
    the resolution part lands", its predecessor was shelved, and the queue
    launched it anyway — the battery answered "no candidate bundle for
    .claude/hooks/dev-ledger-gate.sh" and both attempts died proving it could
    not cover behaviour that did not exist. So each child records the one
    before it in `meta.after`, and the queue holds it until that one lands.
    A part that genuinely stands alone says `"independent": true` and breaks
    the chain — as repair 719's second half legitimately did, and it passed on
    its first attempt.
    """
    parent_ids = _as_ids(payload.get("id"))
    parts = payload.get("parts")
    if not parent_ids or not isinstance(parts, list) or len(parts) < 2:
        # One part is not a split: it would retire the parent and lose its
        # attempt history to buy nothing.
        logger.warning("retro_split_malformed", payload=str(payload)[:200])
        return False
    parent = parent_ids[0]
    seeds: list[tuple[RepairSeed, bool]] = []
    for index, raw in enumerate(parts):
        if not isinstance(raw, dict):
            logger.warning("retro_split_malformed", payload=str(payload)[:200])
            return False
        action, probe = _as_text(raw, "action"), _as_text(raw, "probe")
        artifact = _as_text(raw, "artifact")
        part_missing = [
            *([] if action else ["action"]),
            *([] if _probe_shaped(probe) else ["probe"]),
            *([] if artifact else ["artifact"]),
        ]
        if part_missing:
            return await _reject_equipment(
                store,
                "retro_split_part_malformed",
                dict(raw),
                missing=part_missing,
                target_ids=[parent],
                run_id=run_id,
            )
        seeds.append(
            (
                RepairSeed(
                    # The index keeps the children distinct: one seed key for
                    # all of them would silently drop every child but the first.
                    seed_key=f"retro-split-{run_id}-{parent}-{index}",
                    found_by=FoundBy.SELF_REVIEW,
                    repair_class="retro_split",
                    red_evidence=(
                        f"Part {index + 1} of {len(parts)} of repair {parent}, "
                        f"which the retro split into one row per deliverable."
                    ),
                    status=RepairStatus.OPEN,
                    artifact_path=artifact,
                    probe=probe,
                    action=action,
                    meta={"run_id": run_id, "split_from": parent, "part": index + 1},
                ),
                bool(raw.get("independent")),
            )
        )
    written = 0
    previous: int | None = None
    for seed, independent in seeds:
        # Chained by DEFAULT — strict, as every orchestrator surveyed is: the
        # part cannot start until the one before it has landed. `independent`
        # opts out, and an opted-out part is also no link itself: the part
        # after it waits on whatever this one was waiting on.
        after = None if independent else previous
        seeded = (
            replace(seed, meta={**seed.meta, "after": after})
            if after is not None
            else seed
        )
        inserted = await store.insert_repair_seed(seeded)
        if inserted is not None:
            written += 1
            if not independent:
                previous = inserted
    if written == 0:
        logger.warning("retro_split_not_inserted", parent=parent)
        return False
    await store.close_repair(
        parent,
        label=CloseLabel.BECAME_TASK,
        reason=(
            f"split into {written} per-deliverable rows by the retro (run {run_id})"
        ),
    )
    return True


async def _verb_reject(
    store: RetroStore, payload: dict[str, object], run_id: int
) -> bool:
    ids = _as_ids(payload.get("id"))
    reason = _as_text(payload, "reason")
    if len(ids) != 1 or not reason:
        logger.warning("retro_reject_malformed", payload=str(payload)[:200])
        return False
    await store.close_repair(ids[0], label=CloseLabel.REJECTED, reason=reason)
    return True


async def _verb_bot_task(
    store: RetroStore, payload: dict[str, object], run_id: int
) -> bool:
    """The fix needs bot-code edits — dev-cycle work, not the machine's.

    Run 16: six estate-leased rows ordered apps/ renames; every fixer was
    wall-blocked by the write gate. The row closes MARKED (`meta.bot_code`)
    so the report can hand it to the dev cycle instead of re-queueing it.
    """
    ids = _as_ids(payload.get("id"))
    reason = _as_text(payload, "reason")
    if len(ids) != 1 or not reason:
        logger.warning("retro_bot_task_malformed", payload=str(payload)[:200])
        return False
    await store.merge_repair_meta(ids[0], {"bot_code": True})
    await store.close_repair(
        ids[0],
        label=CloseLabel.BECAME_TASK,
        reason=f"bot-code work, outside the machine's estate remit: {reason}",
    )
    return True


_VERBS: dict[str, RetroVerb] = {
    "equip": _verb_equip,
    "cluster": _verb_cluster,
    "split": _verb_split,
    "reject": _verb_reject,
    "bot_task": _verb_bot_task,
}


def _probe_shaped(probe: str) -> bool:
    """Mirror of the DB law (`chk_open_launchable`): a probe the queue runs."""
    return probe.startswith(("cmd: ", "text: "))


def _as_ids(value: object) -> list[int]:
    """Read one id or a list of them; anything unparseable reads as empty."""
    raw = value if isinstance(value, list) else [value]
    out: list[int] = []
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, int):
            return []
        out.append(item)
    return out


def _as_text(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    return value.strip() if isinstance(value, str) else ""


#: The verbs whose payload carries a probe. A verb without one has nothing
#: here to screen, and must pass through untouched: an author cannot correct
#: an objection that was never raised.
_PROBE_VERBS = frozenset({"equip", "cluster", "split"})


def screen_items(
    items: list[dict[str, object]],
) -> tuple[list[dict[str, object]], list[RefusedItem]]:
    """Split proposed items into (acceptable, refused-with-a-reason).

    Screens ONE thing — whether the probe can ever pass. A probe that walks
    into the shared checkout judges a tree the fix was never written to, so
    the row is unwinnable the moment it is written: runs 89-92 spent ten
    attempts proving that, and the queue's own gate now refuses such rows.
    Refusing here instead is what makes the refusal CORRECTABLE — the author
    is still in the loop and can rewrite it, which it does reliably when told
    the reason (3 of 3 in a live probe, 2026-08-18).

    Everything else — malformed shapes, unknown verbs, missing fields — is
    deliberately NOT screened: `ingest_retro` already handles those, and
    re-asking about an objection the screen never raised would be noise.
    """
    kept: list[dict[str, object]] = []
    refused: list[RefusedItem] = []
    for item in items:
        probe = _probe_of(item)
        if probe is not None and not probe_is_hermetic(probe):
            refused.append(RefusedItem(item=item, reason="probe_not_hermetic"))
            continue
        kept.append(item)
    return kept, refused


def _probe_of(item: dict[str, object]) -> str | None:
    """The probe a proposed item carries, or None when it carries none."""
    if not isinstance(item, dict) or len(item) != 1:
        return None
    ((verb, payload),) = item.items()
    if verb not in _PROBE_VERBS or not isinstance(payload, dict):
        return None
    probe = payload.get("probe")
    return probe if isinstance(probe, str) else None


async def ingest_mock_sync(
    store: SelfhealStore, items: list[dict[str, object]], run_id: int
) -> int:
    """Mock-drift findings become proposal rows; the agent never edits mocks."""
    written = 0
    for index, item in enumerate(items):
        evidence = (
            f"{item.get('kind', 'mock drift')}: {item.get('detail', '')} "
            f"({item.get('file', 'unknown file')})"
        )
        inserted = await store.insert_repair_seed(
            RepairSeed(
                seed_key=f"mocksync-{run_id}-{index}",
                found_by=FoundBy.CHECKER,
                repair_class="mock_drift",
                red_evidence=evidence,
                status=RepairStatus.PROPOSAL,
                meta={"run_id": run_id, "file": item.get("file")},
            )
        )
        if inserted is not None:
            written += 1
    return written


async def ingest_checkup(
    store: SelfhealStore, items: list[dict[str, object]], run_id: int
) -> int:
    """`/checkup` is the SECOND unused-signal: metrics only, no proposals."""
    now = datetime.now(UTC)
    for item in items:
        await store.insert_metric(
            scope="artifact",
            name="checkup_unused",
            value=1,
            recorded_at=now,
            meta={
                "source": "checkup",
                "run_id": run_id,
                "artifact": item.get("artifact"),
                "signal": item.get("signal"),
            },
        )
    return len(items)


async def run_one_work(
    *,
    name: str,
    launch: Launch,
    ingest: Callable[..., Awaitable[int]],
    store: SelfhealStore,
    config: ConductorConfig,
    run_id: int,
    tally: _Tally,
    store_meta: SelfhealStore | None = None,
) -> int:
    """Run one work, ingest what the queue accepts, re-ask ONCE for the rest.

    A refused item used to be a dead end: the gate caught an unwinnable order
    and it sat in the queue until a person rewrote it — runs 89-92 lost ten
    attempts and four rows to exactly that. The author is still available at
    this point and, handed the reason verbatim, fixes its own probe reliably
    (3 of 3 in a live probe, 2026-08-18). So the refusal goes back with its
    reason, once; whatever is still refused after that is a shelf, not a
    conversation.

    Returns how many rows were written across both rounds.
    """
    outcome = await run_claude(launch, claude_bin=config.claude_bin)
    # Works spend is recorded ON TOP of the repair budget (split accounting):
    # it is visible, but it never eats Saturday's capacity. Both rounds pay
    # into it, so a re-ask can never be an unmetered turn.
    tally.works_cost_usd += outcome.cost_usd
    tally.works_tokens += outcome.tokens
    if outcome.session_id is not None and store_meta is not None:
        try:
            # Persistence, not auto-resume: the owner can `claude -p -r <id>`
            # — a FAILED work's session most of all, so this write stays
            # ahead of the ok-check.
            await store_meta.merge_run_meta(
                run_id, {f"{name}_session_id": outcome.session_id}
            )
        except asyncpg.PostgresError:
            logger.exception("work_meta_failed", work=name)
    if not outcome.ok:
        logger.warning("work_failed", work=name, error=outcome.error)
        return 0
    kept, refused = screen_items(parse_json_result(outcome.result_text))
    written = await ingest(store, kept, run_id)
    if not refused:
        return written
    logger.info(
        "work_items_refused",
        work=name,
        count=len(refused),
        reasons=sorted({item.reason for item in refused}),
    )
    retry = await run_claude(
        build_reask_launch(
            tuple(refused), repo_root=config.repo_root, limits=config.limits
        ),
        claude_bin=config.claude_bin,
    )
    tally.works_cost_usd += retry.cost_usd
    tally.works_tokens += retry.tokens
    if not retry.ok:
        logger.warning("work_reask_failed", work=name, error=retry.error)
        return written
    # The corrected batch is screened too — a correction that still walks into
    # the checkout is shelved, never ingested on the author's word for it.
    corrected, still_refused = screen_items(parse_json_result(retry.result_text))
    written += await ingest(store, corrected, run_id)
    if still_refused:
        logger.warning(
            "work_items_shelved_after_reask", work=name, count=len(still_refused)
        )
    return written


async def run_works(
    config: ConductorConfig,
    store: SelfhealStore,
    pool: asyncpg.Pool,
    run_id: int,
    tally: _Tally,
) -> None:
    """Run the three Saturday works; each failure DEGRADES, never kills the run.

    The works are unprivileged readers of foreign text; the conductor holds
    the DB rights and moves their sanitized output mechanically (C2 split).
    """
    digest = build_retro_digest(
        await pool.fetch(_DIGEST_ROWS),
        await pool.fetch(_DIGEST_MEDIANS),
        await pool.fetch(_DIGEST_PARKED),
    )
    registry_paths = tuple(sorted(await fetch_artifact_registry(pool)))
    legs = (
        (
            "retro",
            build_retro_launch(
                digest,
                repo_root=config.repo_root,
                limits=config.limits,
                registry_paths=registry_paths,
            ),
            ingest_retro,
        ),
        (
            "mock_sync",
            build_mock_sync_launch(repo_root=config.repo_root, limits=config.limits),
            ingest_mock_sync,
        ),
        (
            "checkup",
            build_checkup_launch(repo_root=config.repo_root, limits=config.limits),
            ingest_checkup,
        ),
    )
    for name, launch, ingest in legs:
        if name not in config.works_legs:
            logger.info("work_skipped_by_config", work=name)
            continue
        logger.info("work_started", work=name)
        before = tally.works_cost_usd
        try:
            written = await run_one_work(
                name=name,
                launch=launch,
                ingest=ingest,
                store=store,
                config=config,
                run_id=run_id,
                tally=tally,
                store_meta=store,
            )
        except asyncpg.PostgresError:
            # A DB hiccup degrades ONE leg, with its name on it — never the
            # whole Saturday (the module promise, now held for DB writes too).
            logger.exception("work_ingest_failed", work=name)
            continue
        logger.info(
            "work_completed",
            work=name,
            written=written,
            cost_usd=tally.works_cost_usd - before,
        )
