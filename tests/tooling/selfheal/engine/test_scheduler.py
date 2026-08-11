"""The pull scheduler: a freed worker takes the next non-conflicting row.

The barrier waves it replaces made one long task idle every other worker in
its wave (live: a ~20-minute hook repair idled three fixers). These tests pin
the behaviour that claim rests on — with events, never sleeps.
"""

from __future__ import annotations

import asyncio

from tooling.selfheal.engine.scheduler import run_ready_queue


async def test_a_freed_worker_pulls_the_next_row_without_waiting_for_a_straggler() -> (
    None
):
    """The whole point of the rewrite: no barrier between the items."""
    started: list[int] = []
    finished: list[int] = []
    release = asyncio.Event()
    others_started = asyncio.Event()

    async def process(item: int, _worker_n: int) -> None:
        started.append(item)
        if len(started) == 4:
            others_started.set()
        if item == 0:
            await release.wait()  # the straggler
        finished.append(item)

    async def drive() -> None:
        await others_started.wait()
        release.set()

    driver = asyncio.create_task(drive())
    await run_ready_queue(
        [0, 1, 2, 3],
        workers=2,
        conflict_key=lambda item: frozenset({f"path/{item}"}),
        process=process,
        should_stop=lambda: False,
        on_skipped=lambda rest: None,
    )
    await driver

    assert sorted(started) == [0, 1, 2, 3]
    # Item 3 could only start while item 0 was still blocked.
    assert finished[-1] == 0


async def test_two_overlapping_rows_never_run_concurrently() -> None:
    live: set[str] = set()
    peak_shared = 0

    async def process(item: str, _worker_n: int) -> None:
        nonlocal peak_shared
        live.add(item)
        peak_shared = max(peak_shared, len({x for x in live if x.startswith("same")}))
        await asyncio.sleep(0)
        live.discard(item)

    await run_ready_queue(
        ["same-a", "same-b", "other"],
        workers=3,
        conflict_key=lambda item: frozenset(
            {"one/path" if item.startswith("same") else "other/path"}
        ),
        process=process,
        should_stop=lambda: False,
        on_skipped=lambda rest: None,
    )

    assert peak_shared == 1


async def test_should_stop_drains_the_remainder_into_skipped_once() -> None:
    drained: list[list[int]] = []
    stop = False

    async def process(item: int, _worker_n: int) -> None:
        nonlocal stop
        stop = True

    await run_ready_queue(
        [1, 2, 3, 4],
        workers=1,
        conflict_key=lambda item: frozenset({f"p{item}"}),
        process=process,
        should_stop=lambda: stop,
        on_skipped=lambda rest: drained.append(list(rest)),
    )

    # ONE drain call carrying the EXACT remainder — the honest remainder the
    # run row reports depends on it.
    assert drained == [[2, 3, 4]]


async def test_every_worker_gets_its_own_slot_number() -> None:
    """`worker_n` names branches and PG_TEST_NS — two live rows must differ."""
    seen: list[int] = []

    async def process(item: int, worker_n: int) -> None:
        seen.append(worker_n)
        await asyncio.sleep(0)

    await run_ready_queue(
        [1, 2, 3],
        workers=2,
        conflict_key=lambda item: frozenset({f"p{item}"}),
        process=process,
        should_stop=lambda: False,
        on_skipped=lambda rest: None,
    )

    assert sorted(set(seen)) == [0, 1]
    assert len(seen) == 3


async def test_a_failing_item_never_kills_the_queue() -> None:
    """`_process_repair` owns its own errors; the scheduler must not abort."""
    done: list[int] = []

    async def process(item: int, _worker_n: int) -> None:
        if item == 1:
            raise RuntimeError("boom")
        done.append(item)

    await run_ready_queue(
        [1, 2, 3],
        workers=2,
        conflict_key=lambda item: frozenset({f"p{item}"}),
        process=process,
        should_stop=lambda: False,
        on_skipped=lambda rest: None,
    )

    assert sorted(done) == [2, 3]
