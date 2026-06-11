"""Unit: _pick_seat is single-tier — pool-only, cap ignored, pool-B gone (AD4)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

from structlog.testing import capture_logs

from libs.ad_intake.channel import Channel
from libs.ad_intake.models import ManagerSeat
from libs.ad_intake.service import IntakeService

_CH = Channel(source="telegram_ad", pool_flag_column="receives_ad_leads", icon="x")


def _seat(tid: int, count: int = 0, last: datetime | None = None) -> ManagerSeat:
    return ManagerSeat(
        telegram_id=tid,
        pseudonym=f"m{tid}",
        last_assigned_at=last,
        assigned_count=count,
    )


def _make_repo(*, pool: list[ManagerSeat]) -> AsyncMock:
    """Repo mock wired for a full submit() transaction (acquire + transaction)."""
    repo = AsyncMock()
    conn = AsyncMock()

    @asynccontextmanager
    async def _acquire() -> AsyncIterator[AsyncMock]:
        yield conn

    tx = MagicMock()
    tx.__aenter__ = AsyncMock(return_value=None)
    tx.__aexit__ = AsyncMock(return_value=False)
    conn.transaction = MagicMock(return_value=tx)
    repo.acquire = MagicMock(side_effect=_acquire)
    repo.find_live_contact_by_phone_on_conn.return_value = None
    repo.find_trashed_contact_by_phone_on_conn.return_value = None
    repo.get_ad_receiver_seats_on_conn.return_value = pool
    repo.create_ad_contact_on_conn.return_value = 99
    return repo


async def test_full_pool_manager_still_receives_lead() -> None:
    # AD4 decision 1: the 10-cap stops gating intake entirely.
    repo = _make_repo(pool=[_seat(1, count=10)])
    svc = IntakeService(repo)
    out = await svc.submit(
        channel=_CH, name="A", age=25, phone_e164="+998901112233", has_ad=True
    )
    assert out.kind == "created"
    assert out.manager_pseudonym == "m1"
    _, kwargs = repo.create_ad_contact_on_conn.await_args
    assert kwargs["assigned_to"] == 1


async def test_round_robin_least_recent_wins_ignoring_load() -> None:
    # Recency alone orders the pool — a seat far above cap still wins when it
    # is the least recently assigned (load is not a tie-breaker any more).
    old = datetime(2026, 6, 1, tzinfo=UTC)
    newer = datetime(2026, 6, 9, tzinfo=UTC)
    repo = _make_repo(pool=[_seat(1, count=15, last=old), _seat(2, count=0, last=newer)])
    svc = IntakeService(repo)
    await svc.submit(
        channel=_CH, name="A", age=25, phone_e164="+998901112233", has_ad=True
    )
    _, kwargs = repo.create_ad_contact_on_conn.await_args
    assert kwargs["assigned_to"] == 1


async def test_non_pool_managers_never_consulted() -> None:
    # AD4 decision 2: pool-B fallback deleted — the all-active-seats query is
    # never made, even with an empty pool.
    repo = _make_repo(pool=[])
    svc = IntakeService(repo)
    await svc.submit(
        channel=_CH, name="A", age=25, phone_e164="+998901112233", has_ad=True
    )
    repo.get_active_seats_on_conn.assert_not_awaited()


async def test_empty_pool_parks_with_no_active_receiver_reason() -> None:
    # AD4 decision 3: park ONLY when the pool is empty; single reason.
    repo = _make_repo(pool=[])
    svc = IntakeService(repo)
    with capture_logs() as logs:
        out = await svc.submit(
            channel=_CH, name="A", age=25, phone_e164="+998901112233", has_ad=True
        )
    assert out.kind == "created"
    assert out.manager_pseudonym is None
    parked = [e for e in logs if e["event"] == "ad_lead_parked"]
    assert parked and parked[0]["contact_id"] == 99
    assert parked[0]["reason"] == "no_active_receiver"
