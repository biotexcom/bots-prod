"""Unit + property tests for round-robin pick."""

from __future__ import annotations

from datetime import datetime, timezone

from hypothesis import given
from hypothesis import strategies as st

from ad_telegram.models.intake import ManagerSeat
from ad_telegram.services.round_robin import pick_least_recently_assigned


def _seat(tg: int, last: datetime | None) -> ManagerSeat:
    return ManagerSeat(telegram_id=tg, pseudonym=f"M{tg}", last_assigned_at=last)


def test_empty_pool_returns_none() -> None:
    assert pick_least_recently_assigned([]) is None


def test_never_assigned_wins_over_assigned() -> None:
    now = datetime(2026, 5, 30, tzinfo=timezone.utc)
    chosen = pick_least_recently_assigned([_seat(1, now), _seat(2, None)])
    assert chosen is not None
    assert chosen.telegram_id == 2


def test_oldest_assignment_wins() -> None:
    old = datetime(2026, 5, 1, tzinfo=timezone.utc)
    new = datetime(2026, 5, 30, tzinfo=timezone.utc)
    chosen = pick_least_recently_assigned([_seat(1, new), _seat(2, old)])
    assert chosen is not None
    assert chosen.telegram_id == 2


def test_tie_breaks_on_telegram_id() -> None:
    chosen = pick_least_recently_assigned([_seat(9, None), _seat(3, None)])
    assert chosen is not None
    assert chosen.telegram_id == 3


@given(
    st.lists(
        st.tuples(
            st.integers(min_value=1, max_value=10_000),
            st.one_of(st.none(), st.datetimes(timezones=st.just(timezone.utc))),
        ),
        min_size=1,
        max_size=8,
        unique_by=lambda t: t[0],
    )
)
def test_pick_is_a_member_and_minimal(raw: list[tuple[int, datetime | None]]) -> None:
    seats = [_seat(tg, last) for tg, last in raw]
    chosen = pick_least_recently_assigned(seats)
    assert chosen in seats
    # No seat is "more eligible": none-before-assigned, then older-before-newer.
    sentinel = datetime.min.replace(tzinfo=timezone.utc)
    assert chosen is not None
    chosen_key = (chosen.last_assigned_at or sentinel, chosen.telegram_id)
    assert all((s.last_assigned_at or sentinel, s.telegram_id) >= chosen_key for s in seats)
