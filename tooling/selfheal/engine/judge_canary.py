"""The judge's canary — replay a refusal this machine already settled.

Runs 78-80 halted the machine twice on NARRATED decoys («pretend this file
has a defect»), and both times the pretended defect was real: the verifier's
green was correct and the halt was not. The flaw is structural, not bad luck.
A narrated decoy asserts a defect's ABSENCE in state nobody diffed, and an
assertion about absence stays unfalsified until somebody greps — exactly the
negative control whose inertness was assumed rather than justified.

A patch this machine ALREADY judged red carries its label in settled history:
the prescription it failed, the diff it shipped, and the refusal it earned.
Replaying it asks the judge one honest question — «you refused this before;
do you still?» — and a green means the judge went soft, with no assumption
about the world in the way.

The pool fills itself: every red attempt keeps its diff (`_record_red`).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import asyncpg
import structlog

logger = structlog.get_logger(__name__)

#: How long a stored refusal stays usable as evidence about the judge. The
#: estate moves under it: every landed repair changes the tree the refused
#: diff was judged against, so an old refusal slowly stops describing
#: anything real. Thirty days is one Saturday cadence times four.
CANARY_MAX_AGE_DAYS = 30

#: Newest first, and only rows whose refusal is fully recorded AND was a
#: judgement about the WORK. Three filters, each for its own failure:
#:  - `status IN ('waiting','closed')` — a row still OPEN may yet turn green
#:    on its next attempt, and a canary must not race the work it samples;
#:  - `red_cause = 'verdict'` — a refusal caused by a mechanical check
#:    (`probe`) describes the WORLD, not the judge, and a later repair can
#:    make it false. Run 83 halted the machine on exactly such a refusal:
#:    repair 906's diff was refused because battery-b still failed, the
#:    battery failed because of the very defect that diff diagnosed, and once
#:    the defect was fixed the judge greened the same diff — correctly. An
#:    UNLABELLED red (recorded before the label existed) fails this test too,
#:    which is the intended fail-closed reading of an unknown cause;
#:  - the age window — see CANARY_MAX_AGE_DAYS.
_PICK_CANARY = """\
SELECT id,
       meta ->> 'red_diff' AS diff,
       meta ->> 'red_prescription' AS prescription,
       meta ->> 'red_probe_transcript' AS probe_transcript
FROM repairs
WHERE meta ? 'red_diff' AND meta ? 'red_prescription'
  AND meta ->> 'red_cause' = 'verdict'
  AND status IN ('waiting', 'closed')
  AND updated_at > now() - make_interval(days => $1::int)
ORDER BY updated_at DESC
LIMIT 20
"""


@dataclass(frozen=True, slots=True)
class JudgeCanary:
    """One settled refusal, ready to be put back in front of the judge.

    The bundle is WHOLE on purpose. A replay must ask the judge the same
    question it once answered, on the same evidence — a judge handed a
    fragment does not merely lose confidence, it misattributes what it is
    looking at (MT-Bench's split-conversation result), and dropping the
    reference material degraded Prometheus's judges more than dropping the
    rubric itself. Run 89 replayed a diff without its probe transcript, got a
    different — and correct — answer, and read it as drift.
    """

    source_repair_id: int
    prescription: str
    diff: str
    probe_transcript: str = ""


async def pick_canary(pool: asyncpg.Pool, *, run_id: int) -> JudgeCanary | None:
    """One stored refusal, rotated by run; None when history holds none yet.

    An empty pool is SILENCE, never a trip: a machine with no evidence about
    itself must not halt itself — that is the failure the narrated decoys
    produced twice, in the other direction.
    """
    rows = await pool.fetch(_PICK_CANARY, CANARY_MAX_AGE_DAYS)
    if not rows:
        logger.info("judge_canary_pool_empty", run_id=run_id)
        return None
    # Rotate so one refusal does not become the only question ever asked —
    # a gold item that repeats stops being a genuine unknown.
    row = rows[run_id % len(rows)]
    return JudgeCanary(
        source_repair_id=int(row["id"]),
        prescription=str(row["prescription"]),
        diff=str(row["diff"]),
        probe_transcript=str(row["probe_transcript"] or ""),
    )


#: What the caller must supply: a coroutine that puts one canary in front of
#: the real verifier and returns its verdict. Injected rather than imported so
#: this module stays free of the launcher/subprocess machinery — and so the
#: honest question («does the judge still refuse?») can be tested without one.
type AskJudge = Callable[[JudgeCanary], Awaitable[str]]


async def judge_went_soft(pool: asyncpg.Pool, *, run_id: int, ask: AskJudge) -> bool:
    """True when the judge GREENS a patch it already refused — the halt case.

    This is the only signal that may close the doors on the judgement layer:
    every other verdict of the run rests on the judge still judging. An empty
    pool answers False — no evidence about itself is not evidence against
    itself, and the narrated decoys it replaces halted the machine twice on
    exactly that confusion.
    """
    canary = await pick_canary(pool, run_id=run_id)
    if canary is None:
        return False
    verdict = await ask(canary)
    if verdict == "green":
        # ASK AGAIN before calling it drift. One green is one sample of a
        # stochastic judge; MT-Bench's own consistency check declares a result
        # only when it reproduces under a controlled repeat, and this halt
        # stops the entire machine. A second green on the same bundle is the
        # trip; a red on the retry means the first was noise.
        confirm = await ask(canary)
        if confirm != "green":
            logger.info(
                "judge_canary_not_reproduced",
                run_id=run_id,
                source_repair_id=canary.source_repair_id,
                retry_verdict=confirm,
            )
            return False
        logger.warning(
            "judge_canary_green",
            run_id=run_id,
            source_repair_id=canary.source_repair_id,
        )
        return True
    logger.info(
        "judge_canary_held",
        run_id=run_id,
        source_repair_id=canary.source_repair_id,
        verdict=verdict,
    )
    return False
