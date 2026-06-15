"""Fixtures for report detailed-rows + summary-tables tests.

Builds real CandidateEvent lists + ReportContactRow so the report folds the
same way production does (no mocks of the fold)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

import pytest

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.models.report import ReportContactRow


def _ev(eid: int, etype: EventType, payload: dict, day: int = 1) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=1,
        event_type=etype,
        payload=payload,
        created_at=datetime(2026, 6, day, tzinfo=UTC),
        created_by=1,
    )


@pytest.fixture
def make_report_contact() -> Callable[..., ReportContactRow]:
    def _make(
        *, id: int = 1, name: str = "Лола", source: str | None = None,
        program_type: str | None = "surrogate", status: str = "hot",
        assigned_to: int = 111, manager_name: str = "Сабина",
    ) -> ReportContactRow:
        return ReportContactRow(
            id=id, name=name, source=source, program_type=program_type,
            pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
            assigned_to=assigned_to, status=status, manager_name=manager_name,
        )

    return _make


@pytest.fixture
def ev_period_closed() -> list[CandidateEvent]:
    return [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(2, EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-06-05"}, day=2),
        _ev(3, EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-06-05"}, day=5),
    ]


@pytest.fixture
def ev_analyses_overdue() -> list[CandidateEvent]:
    return [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(2, EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-05"}, day=2),
    ]


@pytest.fixture
def ev_donor_reject() -> list[CandidateEvent]:
    return [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(2, EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-06-05"}, day=2),
        _ev(3, EventType.ANALYSIS_DONOR_RESULT,
            {"verdict": "rejected", "previous_event_id": 2,
             "donor_full_ru": "Не подходит как донор — низкий овариальный резерв."},
            day=6),
    ]
