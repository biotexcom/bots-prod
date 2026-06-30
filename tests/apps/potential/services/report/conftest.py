"""Fixtures for report detailed-rows + summary-tables tests.

Builds real CandidateEvent lists + ReportContactRow so the report folds the
same way production does (no mocks of the fold)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ProgramType
from apps.potential.models.report import ReportContactRow

type _Grouped = dict[str, list[tuple[ReportContactRow, list[CandidateEvent]]]]


def _ev(
    eid: int, etype: EventType, payload: dict[str, Any], day: int = 1
) -> CandidateEvent:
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
        *,
        id: int = 1,  # noqa: A002 — mirrors DB column
        name: str = "Лола",
        source: str | None = None,
        program_type: str | None = "surrogate",
        status: str = "hot",
        assigned_to: int = 111,
        manager_name: str = "Сабина",
    ) -> ReportContactRow:
        return ReportContactRow(
            id=id,
            name=name,
            source=source,
            program_type=ProgramType(program_type) if program_type else None,
            pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
            assigned_to=assigned_to,
            status=status,
            manager_name=manager_name,
        )

    return _make


@pytest.fixture
def ev_period_closed() -> list[CandidateEvent]:
    return [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-06-05"},
            day=2,
        ),
        _ev(
            3,
            EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-06-05"},
            day=5,
        ),
    ]


@pytest.fixture
def ev_analyses_overdue() -> list[CandidateEvent]:
    return [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-05"},
            day=2,
        ),
    ]


@pytest.fixture
def ev_donor_reject() -> list[CandidateEvent]:
    return [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-06-05"},
            day=2,
        ),
        _ev(
            3,
            EventType.ANALYSIS_DONOR_RESULT,
            {
                "verdict": "rejected",
                "previous_event_id": 2,
                "donor_full_ru": "Не подходит как донор — низкий овариальный резерв.",
            },
            day=6,
        ),
    ]


def _grouped(contact: ReportContactRow, events: list[CandidateEvent]) -> _Grouped:
    return {contact.manager_name: [(contact, events)]}


@pytest.fixture
def folded_join_no_flight(
    make_report_contact: Callable[..., ReportContactRow],
) -> _Grouped:
    contact = make_report_contact(id=10, name="Гуля")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(2, EventType.CONTACT_JOINED_PROGRAM, {"reason_code": "joined"}, day=10),
    ]
    return _grouped(contact, events)


@pytest.fixture
def folded_coke_auto_stop(
    make_report_contact: Callable[..., ReportContactRow],
) -> _Grouped:
    contact = make_report_contact(id=11, name="Нилу")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-06-02"},
            day=2,
        ),
        _ev(
            3,
            EventType.ACTION_CANCELLED,
            {
                "reason_code": "stopped_coke",
                "stop_date": "2026-06-10",
                "auto_trigger": "dif_injected",
            },
            day=10,
        ),
    ]
    return _grouped(contact, events)


@pytest.fixture
def folded_double_analyses(
    make_report_contact: Callable[..., ReportContactRow],
) -> _Grouped:
    contact = make_report_contact(id=12, name="Зухра")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-03"},
            day=2,
        ),
        _ev(3, EventType.ANALYSIS_SUBMITTED, {"submitted_at": "2026-06-03"}, day=3),
        _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-08", "is_retake": True},
            day=5,
        ),
        _ev(5, EventType.ANALYSIS_SUBMITTED, {"submitted_at": "2026-06-08"}, day=8),
    ]
    return _grouped(contact, events)


@pytest.fixture
def reassigned_only(
    make_report_contact: Callable[..., ReportContactRow],
) -> _Grouped:
    # Decision (design §Table 3): reassignment is NOT an exit — she stays in the
    # system under another manager, shown for transparency only.
    contact = make_report_contact(id=20, name="Дилноза")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(2, EventType.CONTACT_REASSIGNED, {"reason_code": "reassigned"}, day=8),
    ]
    return _grouped(contact, events)


@pytest.fixture
def doctor1_rejected(
    make_report_contact: Callable[..., ReportContactRow],
) -> _Grouped:
    # Doctor-1 reject (🔴) is a 🥼 Не подходит failure (Table 2).
    contact = make_report_contact(id=21, name="Феруза")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(2, EventType.ANALYSIS_RESULT, {"verdict": "rejected"}, day=6),
    ]
    return _grouped(contact, events)


@pytest.fixture
def overdue_analyses_grouped(
    make_report_contact: Callable[..., ReportContactRow],
) -> _Grouped:
    # One open analyses stage whose appointment is past `now` → 🟠 overdue,
    # not 💤 idle (an action is assigned).
    contact = make_report_contact(id=22, name="Озода")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-05"},
            day=2,
        ),
    ]
    return _grouped(contact, events)
