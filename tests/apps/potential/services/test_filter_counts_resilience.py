"""Bug 4 — a corrupt contact must not blow up the filter counts either."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import pytest
from structlog.testing import capture_logs

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, FilterCategory
from apps.potential.services.filter_counts_service import FilterCountsService

pytestmark = pytest.mark.asyncio


def _sched(contact_id: int, *, appointment_date: str | None) -> CandidateEvent:
    payload: dict[str, object] = {"kind": "analysis"}
    if appointment_date is not None:
        payload["appointment_date"] = appointment_date
    return CandidateEvent(
        id=contact_id * 10,
        contact_id=contact_id,
        event_type=EventType.ACTION_SCHEDULED,
        payload=payload,
        created_at=datetime(2026, 4, 2),
        created_by=None,
    )


async def test_corrupt_contacts_skipped_clean_contact_still_counted() -> None:
    # Contact 1 is clean (no events → IDLE) and MUST still be counted; contacts
    # 2 (bad date → ValueError) and 3 (missing key → KeyError) are skipped + logged.
    # Asserting the IDLE count == 1 pins that the clean contact survives — a
    # mutation that also dropped it (e.g. mis-scoped continue) would fail here.
    reader = AsyncMock()
    reader.get_active_ids.return_value = {1: None, 2: None, 3: None}
    events = AsyncMock()
    events.get_batch_for_contacts.return_value = {
        2: [_sched(2, appointment_date="not-a-date")],  # ValueError
        3: [_sched(3, appointment_date=None)],  # KeyError (missing key)
    }
    service = FilterCountsService(reader=reader, events=events)

    with capture_logs() as logs:
        counts = await service.compute_counts(1)

    assert counts[FilterCategory.IDLE] == 1  # the clean contact was counted
    failed = {e["contact_id"] for e in logs if e["event"] == "candidate_fold_failed"}
    assert failed == {2, 3}


async def test_real_bug_typeerror_still_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The per-contact guard is NARROW (ValueError, KeyError): a genuine bug
    # (TypeError) inside the fold MUST still escape, never be swallowed as
    # data-corruption. Pins the except tuple — widening it to TypeError fails this.
    reader = AsyncMock()
    reader.get_active_ids.return_value = {1: None}
    events = AsyncMock()
    events.get_batch_for_contacts.return_value = {
        1: [_sched(1, appointment_date="2026-04-02")]
    }
    service = FilterCountsService(reader=reader, events=events)

    def boom(*_a: object, **_k: object) -> None:
        raise TypeError("genuine bug")

    monkeypatch.setattr(
        "apps.potential.services.filter_counts_service.fold_card_states", boom
    )
    with pytest.raises(TypeError, match="genuine bug"):
        await service.compute_counts(1)
