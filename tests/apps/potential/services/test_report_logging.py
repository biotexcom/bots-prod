from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from unittest.mock import AsyncMock

import pytest
from structlog.testing import capture_logs


def _mocks(
    contacts: list[object], events: Mapping[int, object]
) -> tuple[AsyncMock, AsyncMock]:
    report_repo = AsyncMock()
    report_repo.get_report_contacts.return_value = contacts
    events_repo = AsyncMock()
    events_repo.get_batch_for_contacts.return_value = events
    return report_repo, events_repo


@pytest.mark.asyncio
async def test_report_emits_built_event() -> None:
    from datetime import UTC, datetime

    from apps.potential.models.candidate_event import CandidateEvent
    from apps.potential.models.enums import EventType, ProgramType
    from apps.potential.models.report import ReportContactRow
    from apps.potential.services.pipeline_report_service import PipelineReportService

    contact = ReportContactRow(
        id=1,
        name="Лола",
        source=None,
        program_type=ProgramType.SURROGATE,
        pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
        assigned_to=111,
        status="hot",
        manager_name="Сабина",
    )
    events = {
        1: [
            CandidateEvent(
                id=1,
                contact_id=1,
                event_type=EventType.ADDED_TO_PIPELINE,
                payload={"disposition": "wants_program"},
                created_at=datetime(2026, 6, 1, tzinfo=UTC),
                created_by=1,
            )
        ]
    }
    report_repo, events_repo = _mocks([contact], events)
    svc = PipelineReportService(report_repo=report_repo, events_repo=events_repo)
    with capture_logs() as logs:
        await svc.build_file(date(2026, 6, 1), date(2026, 6, 15), kind="this_month")
    assert "report_built" in {e["event"] for e in logs}


@pytest.mark.asyncio
async def test_empty_emits_report_empty() -> None:
    from apps.potential.services.pipeline_report_service import PipelineReportService

    report_repo, events_repo = _mocks([], {})
    svc = PipelineReportService(report_repo=report_repo, events_repo=events_repo)
    with capture_logs() as logs:
        await svc.build_file(date(2026, 5, 1), date(2026, 5, 31), kind="last_month")
    assert "report_empty" in {e["event"] for e in logs}
