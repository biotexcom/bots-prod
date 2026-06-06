"""Phase B: ad intake computes + persists has_uz_phone via the shared helper."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

from libs.ad_intake import Channel, IntakeService, ManagerSeat

_TG = Channel(
    source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="i"
)


def _make_repo() -> AsyncMock:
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
    repo.get_ad_receiver_seats_on_conn.return_value = [
        ManagerSeat(
            telegram_id=7, pseudonym="A", last_assigned_at=None, assigned_count=0
        )
    ]
    repo.get_active_seats_on_conn.return_value = []
    repo.create_ad_contact_on_conn.return_value = 99
    return repo


async def test_create_passes_has_uz_phone_true() -> None:
    repo = _make_repo()
    svc = IntakeService(repo)
    await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="T",
        age=30,
        phone_e164="+998901234567",
        has_ad=True,
    )

    _, kwargs = repo.create_ad_contact_on_conn.await_args
    assert kwargs["has_uz_phone"] is True


async def test_create_passes_has_uz_phone_false_for_foreign() -> None:
    repo = _make_repo()
    svc = IntakeService(repo)
    await svc.submit(
        channel=_TG,
        telegram_id=1,
        name="T",
        age=30,
        phone_e164="+79161234567",
        has_ad=True,
    )

    _, kwargs = repo.create_ad_contact_on_conn.await_args
    assert kwargs["has_uz_phone"] is False
