from __future__ import annotations

import io
from datetime import UTC, date, datetime
from typing import Any
from unittest.mock import AsyncMock

import openpyxl
import pytest

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ProgramType
from potential.models.report import ReportContactRow
from potential.services.pipeline_report_service import PipelineReportService


def _contact() -> ReportContactRow:
    return ReportContactRow(
        id=1,
        name="Лола",
        source=None,
        program_type=ProgramType.SURROGATE,
        pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
        assigned_to=111,
        status="hot",
        manager_name="Сабина",
    )


def _events() -> list[CandidateEvent]:
    return [
        CandidateEvent(
            id=1,
            contact_id=1,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload={"disposition": "wants_program"},
            created_at=datetime(2026, 6, 1, tzinfo=UTC),
            created_by=1,
        ),
        CandidateEvent(
            id=2,
            contact_id=1,
            event_type=EventType.ACTION_SCHEDULED,
            payload={"kind": "period_waiting", "expected_date": "2026-06-05"},
            created_at=datetime(2026, 6, 2, tzinfo=UTC),
            created_by=1,
        ),
    ]


@pytest.fixture
def report_repo_with_one_girl() -> AsyncMock:
    repo = AsyncMock()
    repo.get_report_contacts.return_value = [_contact()]
    return repo


@pytest.fixture
def events_one_girl() -> AsyncMock:
    repo = AsyncMock()
    repo.get_batch_for_contacts.return_value = {1: _events()}
    return repo


@pytest.mark.asyncio
async def test_empty_window_returns_none() -> None:
    repo = AsyncMock()
    repo.get_report_contacts.return_value = []
    events = AsyncMock()
    svc = PipelineReportService(report_repo=repo, events_repo=events)
    out = await svc.build_file(date(2026, 5, 1), date(2026, 5, 31), kind="last_month")
    assert out is None


@pytest.mark.asyncio
async def test_db_error_is_wrapped_in_report_build_error() -> None:
    # The service wraps infra failures at its boundary so the handler/tool catch
    # a single ReportBuildError (not raw asyncpg) — and the failure can't vanish.
    import asyncpg

    from potential.errors import ReportBuildError

    repo = AsyncMock()
    repo.get_report_contacts.side_effect = asyncpg.PostgresError("db down")
    svc = PipelineReportService(report_repo=repo, events_repo=AsyncMock())
    with pytest.raises(ReportBuildError):
        await svc.build_file(date(2026, 6, 1), date(2026, 6, 15), kind="this_month")


@pytest.mark.asyncio
async def test_compact_data_db_error_is_wrapped() -> None:
    import asyncpg

    from potential.errors import ReportBuildError

    repo = AsyncMock()
    repo.get_report_contacts.side_effect = asyncpg.InterfaceError("pool closed")
    svc = PipelineReportService(report_repo=repo, events_repo=AsyncMock())
    with pytest.raises(ReportBuildError):
        await svc.compact_data(date(2026, 6, 1), date(2026, 6, 15))


@pytest.mark.asyncio
async def test_non_empty_produces_xlsx(
    report_repo_with_one_girl: AsyncMock, events_one_girl: AsyncMock
) -> None:
    svc = PipelineReportService(
        report_repo=report_repo_with_one_girl, events_repo=events_one_girl
    )
    out = await svc.build_file(date(2026, 6, 1), date(2026, 6, 15), kind="this_month")
    assert out is not None
    assert out.filename == "Потенциальные_2026-06.xlsx"
    book = openpyxl.load_workbook(io.BytesIO(out.data))
    assert "📊 Сводка" in book.sheetnames[0]
    assert any(name.startswith("👤") for name in book.sheetnames)


@pytest.mark.asyncio
async def test_uzbek_report_renders_in_uzbek(
    report_repo_with_one_girl: AsyncMock, events_one_girl: AsyncMock
) -> None:
    # The report builds inside asyncio.to_thread; contextvars (the language set
    # by LangMiddleware) propagate into the thread, so an Uzbek manager gets an
    # all-Uzbek file — filename stem + sheet titles + column headers.
    from libs.i18n import _lang_var

    token = _lang_var.set("uz")
    try:
        svc = PipelineReportService(
            report_repo=report_repo_with_one_girl, events_repo=events_one_girl
        )
        out = await svc.build_file(
            date(2026, 6, 1), date(2026, 6, 15), kind="this_month"
        )
        assert out is not None
        assert out.filename == "Potensial_2026-06.xlsx"
        book = openpyxl.load_workbook(io.BytesIO(out.data))
        assert "📊 Hisobot" in book.sheetnames[0]
        # the per-manager sheet's first column header is Uzbek
        mgr_sheet = next(book[n] for n in book.sheetnames if n.startswith("👤"))
        assert mgr_sheet["B1"].value == "Qiz"  # A is the № column
    finally:
        _lang_var.reset(token)


# --- §11.3: compact_data == the file's full per-manager dataset + scope filters

_S, _E = date(2026, 6, 1), date(2026, 6, 10)


def _two_manager_contacts() -> list[ReportContactRow]:
    return [
        ReportContactRow(
            id=1,
            name="Лола",
            source=None,
            program_type=ProgramType.SURROGATE,
            pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
            assigned_to=101,
            status="hot",
            manager_name="Сабина",
        ),
        ReportContactRow(
            id=2,
            name="Зухра",
            source=None,
            program_type=ProgramType.DONOR,
            pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
            assigned_to=102,
            status="hot",
            manager_name="Камола",
        ),
    ]


def _two_manager_events() -> dict[int, list[CandidateEvent]]:
    def ev(
        eid: int, cid: int, etype: EventType, payload: dict[str, Any], day: int
    ) -> CandidateEvent:
        return CandidateEvent(
            id=eid,
            contact_id=cid,
            event_type=etype,
            payload=payload,
            created_at=datetime(2026, 6, day, tzinfo=UTC),
            created_by=1,
        )

    return {
        # Лола: period waiting expected 06-03 → OVERDUE at end 06-10
        1: [
            ev(1, 1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
            ev(
                2,
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-06-03"},
                2,
            ),
        ],
        # Зухра (donor): period waiting expected 06-20 → NOT overdue
        2: [
            ev(3, 2, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
            ev(
                4,
                2,
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-06-20"},
                2,
            ),
        ],
    }


@pytest.fixture
def report_repo_two_managers() -> AsyncMock:
    repo = AsyncMock()
    repo.get_report_contacts.return_value = _two_manager_contacts()
    return repo


@pytest.fixture
def events_two() -> AsyncMock:
    repo = AsyncMock()
    repo.get_batch_for_contacts.return_value = _two_manager_events()
    return repo


@pytest.mark.asyncio
async def test_compact_data_carries_chain_and_summary(
    report_repo_two_managers: AsyncMock, events_two: AsyncMock
) -> None:
    svc = PipelineReportService(
        report_repo=report_repo_two_managers, events_repo=events_two
    )
    data = await svc.compact_data(_S, _E)
    mgr = data["Сабина"]
    assert "girls" in mgr and "summary" in mgr
    girl = mgr["girls"][0]
    assert girl["name"] == "Лола"
    assert "chain" in girl  # chain = the detailed rows
    assert "funnel" in mgr["summary"]  # the summary tables' numbers
    # no raw event payloads leak (the chain is RowOut, not events)
    assert "payload" not in girl


@pytest.mark.asyncio
async def test_compact_data_scope_one_girl(
    report_repo_two_managers: AsyncMock, events_two: AsyncMock
) -> None:
    svc = PipelineReportService(
        report_repo=report_repo_two_managers, events_repo=events_two
    )
    data = await svc.compact_data(_S, _E, name="Лола")
    names = {g["name"] for m in data.values() for g in m["girls"]}
    assert names == {"Лола"}  # Лола kept, Зухра dropped (not vacuous on empty)


@pytest.mark.asyncio
async def test_compact_data_scope_manager(
    report_repo_two_managers: AsyncMock, events_two: AsyncMock
) -> None:
    svc = PipelineReportService(
        report_repo=report_repo_two_managers, events_repo=events_two
    )
    data = await svc.compact_data(_S, _E, manager="Камола")
    assert set(data) == {"Камола"}


@pytest.mark.asyncio
async def test_compact_data_only_overdue_excludes_non_overdue(
    report_repo_two_managers: AsyncMock, events_two: AsyncMock
) -> None:
    svc = PipelineReportService(
        report_repo=report_repo_two_managers, events_repo=events_two
    )
    data = await svc.compact_data(_S, _E, only_overdue=True)
    # Камола is pruned entirely (her only girl is not overdue) — locks the
    # `if kept:` empty-manager guard, which the `names` set alone misses.
    assert set(data) == {"Сабина"}
    names = {g["name"] for m in data.values() for g in m["girls"]}
    assert names == {"Лола"}  # overdue kept; Зухра (future due) dropped


@pytest.mark.asyncio
async def test_compact_data_only_donors_keeps_donor_programs(
    report_repo_two_managers: AsyncMock, events_two: AsyncMock
) -> None:
    svc = PipelineReportService(
        report_repo=report_repo_two_managers, events_repo=events_two
    )
    data = await svc.compact_data(_S, _E, only_donors=True)
    names = {g["name"] for m in data.values() for g in m["girls"]}
    assert names == {"Зухра"}  # only the donor-program girl


def test_filename_single_day_form() -> None:
    from potential.services.pipeline_report_service import _filename

    name = _filename("today", date(2026, 6, 15), date(2026, 6, 15))
    assert name == "Потенциальные_2026-06-15.xlsx"


def test_filename_free_text_range_form() -> None:
    from potential.services.pipeline_report_service import _filename

    name = _filename("custom", date(2026, 5, 1), date(2026, 5, 15))
    assert name == "Потенциальные_2026-05-01_15.xlsx"
