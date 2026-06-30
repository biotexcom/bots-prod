"""Bug 4 — a single corrupt-date contact must not blank the whole list."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import pytest
from structlog.testing import capture_logs

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.list_page import ContactRow
from apps.potential.services.list_service import ListPageService

pytestmark = pytest.mark.asyncio


def _contact(i: int) -> ContactRow:
    return ContactRow(id=i, name=f"C{i}", pipeline_added_at=datetime(2026, 4, 1))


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


async def test_corrupt_and_missing_key_contacts_are_skipped_others_render() -> None:
    reader = AsyncMock()
    reader.get_page.return_value = [_contact(1), _contact(2), _contact(3)]
    events = AsyncMock()
    events.get_batch_for_contacts.return_value = {
        2: [_sched(2, appointment_date="not-a-date")],  # ValueError
        3: [_sched(3, appointment_date=None)],  # KeyError (missing key)
    }  # contact 1 has no events → clean EMPTY row
    service = ListPageService(reader=reader, events=events)

    with capture_logs() as logs:
        page = await service.fetch_page(1, filter_=None, page=1)

    rendered_ids = {r.id for r in page.rows}
    assert rendered_ids == {1}
    failed = {e["contact_id"] for e in logs if e["event"] == "candidate_fold_failed"}
    assert failed == {2, 3}


async def test_real_bug_typeerror_still_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader = AsyncMock()
    reader.get_page.return_value = [_contact(1)]
    events = AsyncMock()
    events.get_batch_for_contacts.return_value = {}
    service = ListPageService(reader=reader, events=events)

    def boom(*_a: object, **_k: object) -> None:
        raise TypeError("genuine bug")

    monkeypatch.setattr(ListPageService, "_build_candidate_row", staticmethod(boom))
    with pytest.raises(TypeError, match="genuine bug"):
        await service.fetch_page(1, filter_=None, page=1)
