"""Drift-lock: parking a lead emits the ad_lead_parked business event."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

from structlog.testing import capture_logs

from libs.ad_intake.channel import Channel
from libs.ad_intake.models import AdDedupMatch
from libs.ad_intake.service import IntakeService

_CH = Channel(
    source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="x"
)


def _make_submit_repo(*, dedup: AdDedupMatch | None) -> AsyncMock:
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
    repo.find_live_contact_by_phone_on_conn.return_value = dedup
    repo.find_trashed_contact_by_phone_on_conn.return_value = None
    repo.get_ad_receiver_seats_on_conn.return_value = []
    repo.get_active_seats_on_conn.return_value = []
    repo.create_ad_contact_on_conn.return_value = 99
    return repo


async def test_parked_lead_emits_business_event() -> None:
    repo = AsyncMock()
    repo.get_ad_receiver_seats_on_conn.return_value = []
    repo.get_active_seats_on_conn.return_value = []
    repo.create_ad_contact_on_conn.return_value = 42
    svc = IntakeService(repo)
    with capture_logs() as logs:
        await svc._create(object(), _CH, None, None, True, "998901112233")
    events = [e for e in logs if e["event"] == "ad_lead_parked"]
    assert events and events[0]["contact_id"] == 42
    assert events[0]["reason"] == "no_active_trainee"


async def test_parked_all_full_reason() -> None:
    from libs.ad_intake.models import ManagerSeat

    full = ManagerSeat(
        telegram_id=1, pseudonym="m1", last_assigned_at=None, assigned_count=10
    )
    repo = AsyncMock()
    repo.get_ad_receiver_seats_on_conn.return_value = [full]
    repo.get_active_seats_on_conn.return_value = [full]
    repo.create_ad_contact_on_conn.return_value = 43
    svc = IntakeService(repo)
    with capture_logs() as logs:
        await svc._create(object(), _CH, None, None, True, "998901112244")
    events = [e for e in logs if e["event"] == "ad_lead_parked"]
    assert events and events[0]["reason"] == "all_full"


async def test_refresh_park_also_emits_parked_event() -> None:
    # A duplicate obzvon-stage lead that resurfaces while NO seat is under-cap
    # gets parked by refresh_ad_contact_on_conn (status='new'). It MUST emit the
    # canonical ad_lead_parked event too — not only ad_lead_duplicate_resurfaced
    # — so refresh-parked leads are counted like created-parked ones.
    repo = _make_submit_repo(
        dedup=AdDedupMatch(contact_id=77, status="called", assigned_pseudonym=None)
    )
    svc = IntakeService(repo)
    with capture_logs() as logs:
        await svc.submit(
            channel=_CH, name=None, age=None, phone_e164="+998901112255", has_ad=True
        )
    parked = [e for e in logs if e["event"] == "ad_lead_parked"]
    assert parked and parked[0]["contact_id"] == 77
    assert parked[0]["reason"] == "no_active_trainee"
    # the refresh write was called with assigned_to=None (parked)
    _, kwargs = repo.refresh_ad_contact_on_conn.await_args
    assert kwargs["assigned_to"] is None
