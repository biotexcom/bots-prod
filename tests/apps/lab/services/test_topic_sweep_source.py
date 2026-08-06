"""LabOverdueTopicSource — the 5h/48h closed-round predicate + the 12h open rule.

lab-one §4.1. An OPEN round keeps the shipped blanket 12h-idle rule. A CLOSED
round dies when it has been quiet for 5h AND its manager↔lab exchange is
finished, or unconditionally at the 48h hygiene ceiling.
"""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

from hypothesis import given
from hypothesis import strategies as st

from apps.lab.config import LabConfig
from apps.lab.repositories.lab_repo import LabRepository, OverdueTopicRow
from apps.lab.services.topic_sweep_source import (
    CLOSED_CEILING_HOURS,
    CLOSED_QUIET_HOURS,
    LabOverdueTopicSource,
    send_id_from_key,
)
from libs.flows.delivered_refs import DeliveredRefsRepo
from libs.flows.observer_proposals import ObserverProposalsRepo
from libs.topics.topic_service import OverdueTopic
from tests.apps.lab.conftest import one_room

KNOWN_LAB = 7
GROUP_ID = -1001234567890
NOW = datetime(2026, 6, 26, 12, tzinfo=UTC)


def _registry() -> dict[int, LabConfig]:
    return {
        KNOWN_LAB: LabConfig(
            lab_id=KNOWN_LAB,
            name="Lab",
            rooms=one_room(GROUP_ID),
        )
    }


def _row(*, send_id: int = 1, idle_hours: float = 0.0) -> OverdueTopicRow:
    return OverdueTopicRow(
        id=send_id,
        lab_id=KNOWN_LAB,
        topic_thread_id=55,
        last_activity_at=NOW - timedelta(hours=idle_hours),
    )


def _source(
    rows: list[OverdueTopicRow],
    *,
    closed_hours: float | None = None,
    open_relays: bool = False,
    manager_at_hours: float | None = None,
    relay_at_hours: float | None = None,
) -> LabOverdueTopicSource:
    """A source over fakes. `closed_hours=None` = the round is still open."""
    repo = AsyncMock(spec=LabRepository)
    repo.overdue_topics.return_value = rows
    repo.closing_event_at.return_value = (
        None if closed_hours is None else NOW - timedelta(hours=closed_hours)
    )
    # The pre-delete belt re-reads the send; by default it agrees with the row.
    repo.get.return_value = SimpleNamespace(
        last_activity_at=rows[0].last_activity_at if rows else NOW
    )
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    delivered.latest_manager_msg_at.return_value = (
        None if manager_at_hours is None else NOW - timedelta(hours=manager_at_hours)
    )
    proposals = AsyncMock(spec=ObserverProposalsRepo)
    proposals.open_relays.return_value = [object()] if open_relays else []
    proposals.latest_confirmed_relay_at.return_value = (
        None if relay_at_hours is None else NOW - timedelta(hours=relay_at_hours)
    )
    return LabOverdueTopicSource(
        repo, _registry(), delivered=delivered, proposals=proposals
    )


async def _verdict(source: LabOverdueTopicSource) -> bool:
    items = await source.overdue(NOW)
    assert len(items) == 1
    return items[0].is_deletable


# -- open rounds: the shipped 12h rule, byte-identical ---------------------


async def test_open_idle_11h_not_deletable() -> None:
    assert await _verdict(_source([_row(idle_hours=11)])) is False


async def test_open_idle_13h_deletable() -> None:
    assert await _verdict(_source([_row(idle_hours=13)])) is True


# -- closed rounds: 5h quiet AND a finished exchange -----------------------


async def test_closed_quiet_4h_not_deletable() -> None:
    assert await _verdict(_source([_row(idle_hours=4)], closed_hours=4)) is False


async def test_closed_quiet_exactly_5h_is_deletable() -> None:
    # Pin the `>=` at the exact boundary: the 4h/6h probes around it both stay
    # off the line, so a stray `>` (one extra hour of life for every closed
    # round) would pass every other test in this file.
    assert await _verdict(_source([_row(idle_hours=5)], closed_hours=5)) is True


async def test_closed_quiet_6h_exchange_closed_deletable() -> None:
    assert await _verdict(_source([_row(idle_hours=6)], closed_hours=6)) is True


async def test_closed_quiet_6h_open_relay_holds() -> None:
    source = _source([_row(idle_hours=6)], closed_hours=6, open_relays=True)
    assert await _verdict(source) is False


async def test_closed_quiet_6h_manager_msg_newer_than_relay_holds() -> None:
    # The manager asked something AFTER the lab's last confirmed answer — the
    # exchange is still open, so her room stays.
    source = _source(
        [_row(idle_hours=6)],
        closed_hours=6,
        manager_at_hours=6,
        relay_at_hours=9,
    )
    assert await _verdict(source) is False


async def test_closed_quiet_6h_manager_msg_older_than_relay_deletes() -> None:
    source = _source(
        [_row(idle_hours=6)],
        closed_hours=6,
        manager_at_hours=9,
        relay_at_hours=6,
    )
    assert await _verdict(source) is True


# -- the 48h hygiene ceiling ----------------------------------------------


async def test_closed_49h_deletes_despite_open_relay() -> None:
    source = _source([_row(idle_hours=1)], closed_hours=49, open_relays=True)
    assert await _verdict(source) is True


async def test_closed_activity_resets_the_5h_clock() -> None:
    # Closed 20h ago but somebody wrote an hour ago: the 5h quiet clock counts
    # from the LATER of the two, so the room is not quiet yet (C12).
    assert await _verdict(_source([_row(idle_hours=1)], closed_hours=20)) is False


async def test_the_two_clock_constants_are_the_designs_numbers() -> None:
    assert (CLOSED_QUIET_HOURS, CLOSED_CEILING_HOURS) == (5, 48)


# -- the pre-delete race belt ---------------------------------------------


async def test_a_room_that_woke_up_between_query_and_verdict_is_withdrawn() -> None:
    """G2: the per-row reads take time, and a file may land during them. The
    quiet arms decide on the re-read clock, not on the query's snapshot."""
    source = _source([_row(idle_hours=13)])
    source._repo.get.return_value = SimpleNamespace(  # type: ignore[attr-defined]
        last_activity_at=NOW - timedelta(minutes=2)
    )
    assert await _verdict(source) is False


async def test_the_ceiling_ignores_the_belt() -> None:
    """Activity never resets the hygiene ceiling (C12), so the belt must not be
    able to rescue a round closed 49h ago."""
    source = _source([_row(idle_hours=1)], closed_hours=49)
    source._repo.get.return_value = SimpleNamespace(  # type: ignore[attr-defined]
        last_activity_at=NOW - timedelta(minutes=1)
    )
    assert await _verdict(source) is True


async def test_a_still_quiet_room_survives_the_belt() -> None:
    source = _source([_row(idle_hours=13)])
    source._repo.get.return_value = SimpleNamespace(  # type: ignore[attr-defined]
        last_activity_at=NOW - timedelta(hours=13)
    )
    assert await _verdict(source) is True


# -- registry + query shape -----------------------------------------------


async def test_lab_missing_from_registry_skipped() -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.overdue_topics.return_value = [
        OverdueTopicRow(
            id=1,
            lab_id=KNOWN_LAB,
            topic_thread_id=55,
            last_activity_at=NOW - timedelta(hours=13),
        ),
        OverdueTopicRow(
            id=2,
            lab_id=999,  # unknown lab
            topic_thread_id=66,
            last_activity_at=NOW - timedelta(hours=13),
        ),
    ]
    repo.closing_event_at.return_value = None
    repo.get.return_value = SimpleNamespace(last_activity_at=NOW - timedelta(hours=13))
    source = LabOverdueTopicSource(
        repo,
        _registry(),
        delivered=AsyncMock(spec=DeliveredRefsRepo),
        proposals=AsyncMock(spec=ObserverProposalsRepo),
    )

    items = await source.overdue(NOW)

    assert items == [
        OverdueTopic(group_id=GROUP_ID, thread_id=55, key="send:1", is_deletable=True)
    ]


async def test_the_query_asks_for_both_clocks() -> None:
    """One query, two cutoffs: the loosest quiet clock OR a round closed past
    the ceiling — otherwise a chatty closed topic never reaches the 48h rule."""
    source = _source([])
    await source.overdue(NOW)
    source._repo.overdue_topics.assert_awaited_once_with(  # type: ignore[attr-defined]
        NOW - timedelta(hours=CLOSED_QUIET_HOURS),
        NOW - timedelta(hours=CLOSED_CEILING_HOURS),
    )


def test_send_id_from_key() -> None:
    assert send_id_from_key("send:42") == 42


@given(send_id=st.integers(min_value=1, max_value=2**63 - 1))
def test_send_key_roundtrips_any_id(send_id: int) -> None:
    # The sweep writeback NULLs the row identified by `send_id_from_key`; the
    # key the source emits (`send:{id}`) MUST round-trip to the same id for
    # every possible send id, or the wrong topic is forgotten.
    assert send_id_from_key(f"send:{send_id}") == send_id
