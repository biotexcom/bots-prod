"""fix-1 F2-01 — the sweep pages ONCE per stuck row, then stays quiet.

Live fact 2026-07-21: 7 legacy rows × cron */5 = 14 ERROR lines every 5
minutes, forever — the error topic drowned. ERROR (a page) fires on the 0→1
transition or a CHANGED reason; every repeat is INFO. A row that leaves the
pending set and sticks again pages afresh (owner: «или НОВАЯ девушка застряла»).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

import pytest
import structlog.testing

from apps.potential.services.doctor_dispatch import DoctorDispatchService
from libs.core.timezone import now_tashkent

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


def _stuck_row(contact_id: int = 1, send_id: int = 5) -> dict[str, object]:
    return {
        "contact_id": contact_id,
        "send_id": send_id,
        "collected_at": now_tashkent() - timedelta(hours=2),
    }


@pytest.fixture
def dispatch_stub(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """The service carries __slots__ — patch dispatch_one on the CLASS
    (an instance setattr raises AttributeError; proven by the Plan probe)."""
    stub = AsyncMock(return_value=False)
    monkeypatch.setattr(DoctorDispatchService, "dispatch_one", stub)
    return stub


@pytest.fixture
def service() -> DoctorDispatchService:
    pool = AsyncMock()

    async def _fetch(sql: str, *_a: Any) -> list[dict[str, object]]:
        return [_stuck_row()] if "analyses_collected" in sql else []

    pool.fetch.side_effect = _fetch
    return DoctorDispatchService(pool, AsyncMock())


async def test_stuck_row_pages_exactly_once(
    service: DoctorDispatchService, dispatch_stub: AsyncMock
) -> None:
    with structlog.testing.capture_logs() as logs:
        await service.run_sweep_once()
        await service.run_sweep_once()
    stuck = [e for e in logs if e["event"] == "doctor_dispatch_stuck"]
    assert [e["log_level"] for e in stuck] == ["error", "info"]


async def test_unstuck_then_restuck_pages_again(
    service: DoctorDispatchService, dispatch_stub: AsyncMock
) -> None:
    with structlog.testing.capture_logs() as logs:
        await service.run_sweep_once()  # pages (0→1)
        dispatch_stub.return_value = True
        await service.run_sweep_once()  # dispatches → re-arms
        dispatch_stub.return_value = False
        await service.run_sweep_once()  # pages again (new 0→1)
    stuck = [e for e in logs if e["event"] == "doctor_dispatch_stuck"]
    assert [e["log_level"] for e in stuck] == ["error", "error"]


async def test_changed_reason_pages_afresh(
    service: DoctorDispatchService, dispatch_stub: AsyncMock
) -> None:
    """Post-work mutation gap: the docstring promise «or a CHANGED reason» —
    a still-stuck row whose failure CAUSE changes must page again, or two
    unrelated stuck-row causes silently merge into one suppressed page."""
    with structlog.testing.capture_logs() as logs:
        service._page_row(
            service._row_pages, (1, 5), "doctor_dispatch_stuck", reason="stuck"
        )
        service._page_row(
            service._row_pages, (1, 5), "doctor_dispatch_stuck", reason="stuck"
        )
        service._page_row(
            service._row_pages, (1, 5), "doctor_dispatch_stuck", reason="no_program"
        )
    assert [e["log_level"] for e in logs] == ["error", "info", "error"]
