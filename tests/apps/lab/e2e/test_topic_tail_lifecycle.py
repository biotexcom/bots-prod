"""E2E — the closed round's TAIL: her room outlives the close, then dies (§4.1–§4.4).

The behaviour this proves end-to-end, against a real Postgres and the real
sweep, is a sequence no unit test sees whole:

    close  →  the room SURVIVES  →  the lab says one more thing  →  the room
    survives that too  →  quiet passes  →  the sweep takes it  →  the producer
    can no longer deliver into it

Before lab-one, step 1 deleted the room outright and the lab's last words had
nowhere to land. The unit tests (`test_topic_sweep_source.py`) pin the predicate
over fakes; this file pins that the predicate, the repository's two-cutoff query,
the shared sweep and the delivery guard all agree when wired together — which is
where a two-clock rule is most likely to come apart.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
from aiogram import Bot

from apps.lab.config import LabConfig
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.topic_sweep_source import (
    CLOSED_CEILING_HOURS,
    CLOSED_QUIET_HOURS,
    LabOverdueTopicSource,
)
from libs.core.timezone import now_tashkent
from libs.flows.delivered_refs import DeliveredRefsRepo
from libs.flows.observer_proposals import ObserverProposalsRepo
from libs.lab_link import LabChannelClosedError
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import one_room

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

LAB_ID = 7
GROUP_ID = -100
THREAD_ID = 55
REGISTRY = {LAB_ID: LabConfig(lab_id=LAB_ID, name="L", rooms=one_room(GROUP_ID))}


async def _instant(_seconds: float) -> None:
    """Sender sleeper stub — never wait real time (testing.md §14)."""


async def _spoke_at(pool: asyncpg.Pool, send_id: int, when: datetime) -> None:
    """Place the room's last activity at an exact instant.

    `LabRepository.touch_activity` stamps `now()` — correct in production, and
    useless for driving a clock. The column IS the predicate's input, so the
    test writes it directly rather than sleeping (testing.md §14).
    """
    await pool.execute(
        "UPDATE call_bot.lab_sends SET last_activity_at=$1 WHERE id=$2", when, send_id
    )


async def _closed_long_ago(pool: asyncpg.Pool, send_id: int, when: datetime) -> None:
    """Backdate the round's CLOSING event — the ceiling's only input.

    There is no production writer for «closed N hours ago», and the ceiling must
    be reachable in a test that does not wait two days.
    """
    await pool.execute(
        "UPDATE call_bot.lab_events SET created_at=$1 "
        "WHERE send_id=$2 AND event_type IN ('no_show','cancelled','collected')",
        when,
        send_id,
    )


def _board(repo: LabRepository, bot: AsyncMock) -> BoardService:
    return BoardService(
        repo=repo,
        topic_service=AsyncMock(spec=TopicService),
        sender=GroupSender(bot, sleeper=_instant),
        registry=REGISTRY,
        delivered=AsyncMock(spec=DeliveredRefsRepo),
    )


async def _closed_send(repo: LabRepository) -> int:
    """A round that ARRIVED and then closed with «Kelmadi», topic still bound."""
    send_id = await repo.create_send(
        lab_id=LAB_ID, program=LabProgram.DONOR, passport_file_id="p"
    )
    await repo.set_snapshot(send_id, build_initial_snapshot(LabProgram.DONOR, "X"))
    await repo.set_topic_thread(send_id, THREAD_ID, restored=False, created_by=1)
    await repo.mark_came(send_id, created_by=1)
    await repo.mark_no_show(send_id, created_by=1)
    return send_id


def _source(
    repo: LabRepository,
    *,
    open_relays: bool = False,
    manager_spoke_at: object = None,
    relay_confirmed_at: object = None,
) -> LabOverdueTopicSource:
    """The REAL source over the real repo; only the two thread-keyed libs
    readers are faked, since the exchange state they describe is written by the
    dialog surface, not by intake."""
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    delivered.latest_manager_msg_at.return_value = manager_spoke_at
    proposals = AsyncMock(spec=ObserverProposalsRepo)
    proposals.open_relays.return_value = [object()] if open_relays else []
    proposals.latest_confirmed_relay_at.return_value = relay_confirmed_at
    return LabOverdueTopicSource(
        repo, REGISTRY, delivered=delivered, proposals=proposals
    )


async def _sweep_would_take(
    source: LabOverdueTopicSource, now: object, send_id: int
) -> bool:
    """Will the sweep take THIS room at this instant?

    Two ways to be spared, and the test cares about neither: the query may not
    return the row at all (it was active inside the loosest cutoff), or it may
    return it with a False verdict. Both mean «the room lives», which is the
    only thing an end-to-end test should assert — asserting candidacy would pin
    a query shape that is free to change.
    """
    for item in await source.overdue(now):  # type: ignore[arg-type]
        if item.key == f"send:{send_id}":
            return item.is_deletable
    return False


async def test_the_tail_lives_then_dies_and_the_channel_closes_behind_it(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    send_id = await _closed_send(repo)
    closed_at = await repo.closing_event_at(send_id)
    assert closed_at is not None, "«Kelmadi» must write a closing event"

    # 1. The close itself does NOT delete the topic (§4.1) — the row still
    #    carries its thread, and the sweep says «not yet».
    send = await repo.get(send_id)
    assert send is not None and send.topic_thread_id == THREAD_ID
    source = _source(repo)
    assert (
        await _sweep_would_take(source, closed_at + timedelta(hours=1), send_id)
        is False
    )

    # 2. Four hours later the lab is still inside the quiet window.
    assert (
        await _sweep_would_take(source, closed_at + timedelta(hours=4), send_id)
        is False
    )

    # 3. An OPEN question holds the room open past the quiet window — the
    #    exchange is not finished, so the clock does not matter yet.
    with_open_relay = _source(repo, open_relays=True)
    assert (
        await _sweep_would_take(
            with_open_relay,
            closed_at + timedelta(hours=CLOSED_QUIET_HOURS + 1),
            send_id,
        )
        is False
    )

    # 4. A message RESETS the quiet clock: activity moves, the verdict flips back
    #    to «not yet» even though 5h have passed since the close.
    late = closed_at + timedelta(hours=CLOSED_QUIET_HOURS)
    await _spoke_at(db_pool, send_id, late)
    assert await _sweep_would_take(source, late + timedelta(hours=1), send_id) is False

    # 5. Quiet for 5h AFTER that message, exchange finished → deletable.
    assert (
        await _sweep_would_take(
            source, late + timedelta(hours=CLOSED_QUIET_HOURS, minutes=1), send_id
        )
        is True
    )


async def test_the_48h_ceiling_ignores_the_chatter_that_keeps_resetting_the_quiet_clock(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """Clarify C12 — the two clocks read DIFFERENT instants on purpose.

    The quiet clock reads the later of close and activity, so a message at t+47h
    resets it. The ceiling reads the CLOSING instant alone, so no amount of
    chatter can keep a closed room alive forever. If the ceiling ever consulted
    activity, this test is the one that notices.
    """
    repo = LabRepository(db_pool)
    send_id = await _closed_send(repo)
    closed_at = await repo.closing_event_at(send_id)
    assert closed_at is not None

    # Somebody speaks at t+47h — the quiet clock is fresh, so the quiet ARM
    # alone would say «keep it».
    chatter = closed_at + timedelta(hours=CLOSED_CEILING_HOURS - 1)
    await _spoke_at(db_pool, send_id, chatter)

    source = _source(repo)
    assert (
        await _sweep_would_take(source, chatter + timedelta(minutes=1), send_id)
        is False
    )
    # …and one hour past the CEILING it goes anyway.
    assert (
        await _sweep_would_take(
            source, closed_at + timedelta(hours=CLOSED_CEILING_HOURS), send_id
        )
        is True
    )


async def test_the_sweep_takes_the_room_and_the_producer_can_no_longer_deliver(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """§4.3/§4.4 — deletion is not just cosmetic: it ENDS the channel.

    The producer's `deliver_to_topic` must refuse rather than silently rebuild a
    closed round's room, because a rebuilt room is a room the lab never sees.
    """
    repo = LabRepository(db_pool)
    send_id = await _closed_send(repo)
    closed_at = await repo.closing_event_at(send_id)
    assert closed_at is not None

    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=1)
    board = _board(repo, bot)

    # The sweep runs at the ceiling and takes the topic: the write-back NULLs
    # the thread so the next sweep cannot re-find it.
    source = _source(repo)
    now = closed_at + timedelta(hours=CLOSED_CEILING_HOURS)
    (item,) = await source.overdue(now)
    assert item.is_deletable is True
    await repo.mark_topic_swept(send_id)

    swept = await repo.get(send_id)
    assert swept is not None and swept.topic_thread_id is None

    # The producer now tries to say one more thing into her room.
    with pytest.raises(LabChannelClosedError):
        await board.deliver_message(
            send_id=send_id,
            text_uz="bir narsa",
            files=[],
        )
    # Nothing was posted — the refusal is the whole effect (§4.4).
    bot.send_message.assert_not_awaited()


async def test_an_OPEN_round_is_untouched_by_any_of_this(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """The blanket 12h rule is the shipped behaviour for a live round, and this
    phase must not have moved it: a round with no closing event follows the old
    path, and its room rebuilds lazily on the next press."""
    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=LAB_ID, program=LabProgram.DONOR, passport_file_id="p"
    )
    await repo.set_snapshot(send_id, build_initial_snapshot(LabProgram.DONOR, "X"))
    await repo.set_topic_thread(send_id, THREAD_ID, restored=False, created_by=1)
    await repo.mark_came(send_id, created_by=1)

    now = now_tashkent()
    await _spoke_at(db_pool, send_id, now - timedelta(hours=11))
    source = _source(repo)
    assert await _sweep_would_take(source, now, send_id) is False

    await _spoke_at(db_pool, send_id, now - timedelta(hours=13))
    assert await _sweep_would_take(source, now, send_id) is True


async def test_two_closed_rounds_are_judged_independently(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """One query serves both clocks for every row — a per-row verdict must not
    leak into its neighbour (the query returns a SUPERSET on purpose).

    Both rooms are closed and both are quiet; they differ only in WHEN they
    closed, which is the ceiling's sole input. If the source ever computed one
    verdict for the batch, the young room would die with the old one.
    """
    repo = LabRepository(db_pool)
    young_id = await _closed_send(repo)
    old_id = await _closed_send(repo)

    now = now_tashkent()
    # Age the OLD room's closing event past the ceiling; the young one closed
    # just now. Both have been quiet since — only the close instant differs.
    await _closed_long_ago(db_pool, old_id, now - timedelta(hours=CLOSED_CEILING_HOURS))
    await _spoke_at(db_pool, old_id, now - timedelta(hours=CLOSED_CEILING_HOURS))
    await _spoke_at(db_pool, young_id, now - timedelta(hours=CLOSED_QUIET_HOURS + 1))

    source = _source(repo)
    assert await _sweep_would_take(source, now, old_id) is True
    assert await _sweep_would_take(source, now, young_id) is False


async def test_the_sweep_and_the_delivery_guard_read_the_SAME_fact(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """§4.4 — the refusal is about the ROOM being gone, not the round being over.

    This is the distinction the whole phase turns on, so it is worth an explicit
    test: a CLOSED round whose room is still standing keeps taking messages (that
    is why §4.1 stopped deleting on close). The refusal appears only once the
    sweep has taken the room — and then it must not be quietly undone by the
    lazy rebuild, which is what `_ensure_channel_open` stands in front of.
    """
    repo = LabRepository(db_pool)
    send_id = await _closed_send(repo)
    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=1)
    board = _board(repo, bot)

    # Closed, room still standing → the lab can still be spoken to.
    await board.deliver_message(send_id=send_id, text_uz="salom", files=[])
    assert bot.send_message.await_count == 1

    # The sweep takes the room. NOW the channel is over.
    await repo.mark_topic_swept(send_id)
    with pytest.raises(LabChannelClosedError):
        await board.deliver_message(send_id=send_id, text_uz="yana", files=[])
    assert bot.send_message.await_count == 1, "the refusal posts nothing"

    # An OPEN round whose room was swept is the CONTRAST case: it rebuilds, by
    # design (F2-32's lazy self-heal). Same NULL thread, opposite answer — which
    # is the proof the guard keys on the closing event and not on the thread.
    open_id = await repo.create_send(
        lab_id=LAB_ID, program=LabProgram.DONOR, passport_file_id="p"
    )
    await repo.set_snapshot(open_id, build_initial_snapshot(LabProgram.DONOR, "X"))
    assert await repo.closing_event_at(open_id) is None
    await board.deliver_message(send_id=open_id, text_uz="salom", files=[])
    assert bot.send_message.await_count == 2


async def test_the_two_windows_are_ordered_and_named() -> None:
    """A constants check, deliberately dumb: if someone ever sets the quiet
    window above the ceiling the predicate becomes unreachable in one arm, and
    every behavioural test above would still pass by accident."""
    assert 0 < CLOSED_QUIET_HOURS < CLOSED_CEILING_HOURS
