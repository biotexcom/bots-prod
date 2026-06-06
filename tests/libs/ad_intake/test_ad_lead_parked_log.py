"""Drift-lock: parking a lead emits the ad_lead_parked business event."""

from __future__ import annotations

from unittest.mock import AsyncMock

from structlog.testing import capture_logs

from libs.ad_intake.channel import Channel
from libs.ad_intake.service import IntakeService

_CH = Channel(
    source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="x"
)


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
