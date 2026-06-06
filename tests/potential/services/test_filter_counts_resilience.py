"""Bug 4 — a corrupt contact must not blow up the filter counts either."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import pytest
from structlog.testing import capture_logs

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.services.filter_counts_service import FilterCountsService

pytestmark = pytest.mark.asyncio


def _sched(contact_id: int, appointment_date: str) -> CandidateEvent:
    return CandidateEvent(
        id=contact_id * 10,
        contact_id=contact_id,
        event_type=EventType.ACTION_SCHEDULED,
        payload={"kind": "analysis", "appointment_date": appointment_date},
        created_at=datetime(2026, 4, 2),
        created_by=None,
    )


async def test_corrupt_contact_skipped_counts_still_computed() -> None:
    reader = AsyncMock()
    reader.get_active_ids.return_value = {1: None, 2: None}
    events = AsyncMock()
    events.get_batch_for_contacts.return_value = {2: [_sched(2, "not-a-date")]}
    service = FilterCountsService(reader=reader, events=events)

    with capture_logs() as logs:
        counts = await service.compute_counts(1)

    assert isinstance(counts, dict)  # did NOT raise
    failed = {e["contact_id"] for e in logs if e["event"] == "candidate_fold_failed"}
    assert failed == {2}


async def test_real_bug_typeerror_still_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The per-contact guard is NARROW (ValueError, KeyError): a genuine bug
    # (TypeError) inside the fold MUST still escape, never be swallowed as
    # data-corruption. Pins the except tuple — widening it to TypeError fails this.
    reader = AsyncMock()
    reader.get_active_ids.return_value = {1: None}
    events = AsyncMock()
    events.get_batch_for_contacts.return_value = {1: [_sched(1, "2026-04-02")]}
    service = FilterCountsService(reader=reader, events=events)

    def boom(*_a: object, **_k: object) -> None:
        raise TypeError("genuine bug")

    monkeypatch.setattr(
        "potential.services.filter_counts_service.fold_card_states", boom
    )
    with pytest.raises(TypeError, match="genuine bug"):
        await service.compute_counts(1)
