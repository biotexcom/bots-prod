"""Fold-once optimization (design §7): each girl is folded a single time per
build, not once per builder (sort + detail + summary)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, patch

import pytest

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ProgramType
from apps.potential.models.report import ReportContactRow
from apps.potential.services.pipeline_report_service import PipelineReportService
from apps.potential.services.report.contact_fold import (
    fold_report_contact as _real_fold,
)


@pytest.mark.asyncio
async def test_fold_called_once_per_girl() -> None:
    contact = ReportContactRow(
        id=1,
        name="Лола",
        source=None,
        program_type=ProgramType.SURROGATE,
        pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
        assigned_to=1,
        status="hot",
        manager_name="Сабина",
    )
    events = [
        CandidateEvent(
            id=1,
            contact_id=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload={"disposition": "wants_program"},
            created_at=datetime(2026, 6, 1, tzinfo=UTC),
            created_by=1,
        )
    ]
    repo = AsyncMock()
    repo.get_report_contacts.return_value = [contact]
    evrepo = AsyncMock()
    evrepo.get_batch_for_contacts.return_value = {1: events}
    svc = PipelineReportService(report_repo=repo, events_repo=evrepo)
    with patch(
        "apps.potential.services.pipeline_report_service.fold_report_contact",
        wraps=_real_fold,
    ) as spy:
        await svc.build_file(date(2026, 6, 1), date(2026, 6, 10), kind="custom")
    # one girl → exactly one fold, not three (sort + detail + summary)
    assert spy.call_count == 1
