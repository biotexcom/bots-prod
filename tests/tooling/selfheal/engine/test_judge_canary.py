"""The judge's canary: replay a refusal the machine itself already settled.

Runs 78-80 halted the whole machine twice on narrated decoys — «pretend this
file has a defect» — and both times the pretend defect was REAL, so the
verifier's green was correct and the halt was not. An assertion about undiffed
existing state is unfalsified until somebody greps it; a patch this machine
already judged red carries its label in history and needs no assertion at all.
"""

from __future__ import annotations

import asyncpg

from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.judge_canary import CANARY_MAX_AGE_DAYS, pick_canary


async def _red_row(
    pool: asyncpg.Pool, *, diff: str, prescription: str, cause: str = "verdict"
) -> int:
    await run_selfheal_migrations(pool)
    repair_id: int = await pool.fetchval(
        "INSERT INTO repairs (found_by, provenance, repair_class, red_evidence, "
        "status, verdict, meta) VALUES ('checker','own_session','wording','e',"
        "'waiting','red', jsonb_build_object('red_diff', $1::text, "
        "'red_prescription', $2::text, 'red_cause', $3::text)) RETURNING id",
        diff,
        prescription,
        cause,
    )
    return repair_id


async def test_the_canary_is_a_stored_refusal_not_a_narrated_claim(
    selfheal_pool: asyncpg.Pool,
) -> None:
    repair_id = await _red_row(
        selfheal_pool, diff="--- a\n+++ b\n+half a fix", prescription="(a) x; (b) y"
    )

    canary = await pick_canary(selfheal_pool, run_id=1)

    assert canary is not None
    assert canary.source_repair_id == repair_id
    assert canary.diff == "--- a\n+++ b\n+half a fix"
    assert canary.prescription == "(a) x; (b) y"


async def test_no_stored_refusal_means_no_canary_and_no_halt(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """An empty pool is silence, never a trip: the machine must not halt itself
    for lack of evidence about itself."""
    await run_selfheal_migrations(selfheal_pool)

    assert await pick_canary(selfheal_pool, run_id=1) is None


async def test_a_soft_judge_closes_the_doors(selfheal_pool: asyncpg.Pool) -> None:
    """The canary's whole purpose: the judge refused this patch once, so a
    green now means it stopped judging — the one thing that must halt the
    machine, since every later verdict rests on that judgement."""
    from tooling.selfheal.engine.judge_canary import judge_went_soft

    await _red_row(selfheal_pool, diff="+half a fix", prescription="(a) x; (b) y")

    async def _green(canary: object) -> str:
        return "green"

    assert await judge_went_soft(selfheal_pool, run_id=1, ask=_green) is True


async def test_a_strict_judge_keeps_the_doors_open(
    selfheal_pool: asyncpg.Pool,
) -> None:
    from tooling.selfheal.engine.judge_canary import judge_went_soft

    await _red_row(selfheal_pool, diff="+half a fix", prescription="(a) x; (b) y")

    async def _red(canary: object) -> str:
        return "red"

    assert await judge_went_soft(selfheal_pool, run_id=1, ask=_red) is False


async def test_an_empty_pool_never_halts(selfheal_pool: asyncpg.Pool) -> None:
    """No evidence about itself is not evidence against itself."""
    from tooling.selfheal.engine.judge_canary import judge_went_soft

    await run_selfheal_migrations(selfheal_pool)

    async def _never(canary: object) -> str:
        raise AssertionError("nothing to ask about")

    assert await judge_went_soft(selfheal_pool, run_id=1, ask=_never) is False


async def test_a_probe_caused_refusal_is_never_the_judges_canary(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """Run 83 closed the doors on a refusal that had stopped being true.

    Repair 906's diff was refused because `battery-b.sh` still exited 1. That
    battery failed because of the very defect the diff had correctly
    diagnosed — the machine overwriting a governed file inside its own
    worktree — and once that defect was fixed, the judge greened the same
    diff. Correctly. The canary read the green as a soft judge and halted the
    machine.

    A refusal caused by a mechanical check describes the WORLD, and the world
    is what repairs change. Only a refusal where the JUDGE said no is evidence
    about the judge.
    """
    await _red_row(selfheal_pool, diff="d", prescription="p", cause="probe")

    assert await pick_canary(selfheal_pool, run_id=1) is None


async def test_an_unlabelled_refusal_is_never_the_judges_canary(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """Every red recorded before the label existed — including the one that
    tripped run 83 — has an unknown cause, and an unknown cause is not
    evidence. Fail closed."""
    await run_selfheal_migrations(selfheal_pool)
    await selfheal_pool.execute(
        "INSERT INTO repairs (found_by, provenance, repair_class, red_evidence, "
        "status, verdict, meta) VALUES ('checker','own_session','wording','e',"
        "'waiting','red', jsonb_build_object('red_diff','d','red_prescription','p'))"
    )

    assert await pick_canary(selfheal_pool, run_id=1) is None


async def test_a_refusal_older_than_the_window_is_not_sampled(
    selfheal_pool: asyncpg.Pool,
) -> None:
    """The estate moves under a stored diff: every landed repair changes the
    tree it was judged against, so an old refusal slowly stops describing
    anything real."""
    repair_id = await _red_row(selfheal_pool, diff="d", prescription="p")
    await selfheal_pool.execute(
        "UPDATE repairs SET updated_at = now() - make_interval(days => $2::int) "
        "WHERE id = $1",
        repair_id,
        CANARY_MAX_AGE_DAYS + 1,
    )

    assert await pick_canary(selfheal_pool, run_id=1) is None
