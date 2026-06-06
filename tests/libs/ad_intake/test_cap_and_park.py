"""Unit: _pick_seat drops full seats from the round-robin and signals parking."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

from libs.ad_intake.channel import Channel
from libs.ad_intake.models import ManagerSeat
from libs.ad_intake.service import IntakeService

_CH = Channel(
    source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="x"
)


def _seat(tid: int, count: int, last: datetime | None = None) -> ManagerSeat:
    return ManagerSeat(
        telegram_id=tid,
        pseudonym=f"m{tid}",
        last_assigned_at=last,
        assigned_count=count,
    )


async def test_full_seat_excluded_under_cap_seat_chosen() -> None:
    repo = AsyncMock()
    repo.get_ad_receiver_seats_on_conn.return_value = [_seat(1, 10), _seat(2, 9)]
    svc = IntakeService(repo)
    seat, had_active = await svc._pick_seat(object(), _CH)
    assert seat is not None
    assert seat.telegram_id == 2  # the only under-cap seat
    assert had_active is True


async def test_all_full_parks_with_all_full_reason() -> None:
    repo = AsyncMock()
    repo.get_ad_receiver_seats_on_conn.return_value = [_seat(1, 10)]
    repo.get_active_seats_on_conn.return_value = [_seat(1, 10)]
    svc = IntakeService(repo)
    seat, had_active = await svc._pick_seat(object(), _CH)
    assert seat is None
    assert had_active is True  # active seats existed but all at cap


async def test_no_active_trainee_parks_with_no_active_reason() -> None:
    repo = AsyncMock()
    repo.get_ad_receiver_seats_on_conn.return_value = []
    repo.get_active_seats_on_conn.return_value = []
    svc = IntakeService(repo)
    seat, had_active = await svc._pick_seat(object(), _CH)
    assert seat is None
    assert had_active is False
