from __future__ import annotations

import io
from datetime import UTC, date, datetime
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


@pytest.mark.asyncio
async def test_compact_data_is_small(
    report_repo_with_one_girl: AsyncMock, events_one_girl: AsyncMock
) -> None:
    svc = PipelineReportService(
        report_repo=report_repo_with_one_girl, events_repo=events_one_girl
    )
    data = await svc.compact_data(date(2026, 6, 1), date(2026, 6, 15))
    assert "Сабина" in data
    girl = data["Сабина"][0]
    assert girl["name"] == "Лола"
    assert "stage" in girl and "status" in girl
    # compact: NO raw event payloads leak
    assert "payload" not in girl


@pytest.mark.asyncio
async def test_compact_status_in_program() -> None:
    # _compact_status maps a joined-program girl's card mode to "in_program" —
    # this string is what Claude narrates, so a wrong mapping is a silent bug.
    contact = ReportContactRow(
        id=1,
        name="Гуля",
        source=None,
        program_type=ProgramType.SURROGATE,
        pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
        assigned_to=111,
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
        ),
        CandidateEvent(
            id=2,
            contact_id=1,
            event_type=EventType.CONTACT_JOINED_PROGRAM,
            payload={"reason_code": "joined"},
            created_at=datetime(2026, 6, 10, tzinfo=UTC),
            created_by=1,
        ),
    ]
    repo = AsyncMock()
    repo.get_report_contacts.return_value = [contact]
    events_repo = AsyncMock()
    events_repo.get_batch_for_contacts.return_value = {1: events}
    svc = PipelineReportService(report_repo=repo, events_repo=events_repo)
    data = await svc.compact_data(date(2026, 6, 1), date(2026, 6, 15))
    assert data["Сабина"][0]["status"] == "in_program"


def test_filename_single_day_form() -> None:
    from potential.services.pipeline_report_service import _filename

    name = _filename("today", date(2026, 6, 15), date(2026, 6, 15))
    assert name == "Потенциальные_2026-06-15.xlsx"


def test_filename_free_text_range_form() -> None:
    from potential.services.pipeline_report_service import _filename

    name = _filename("custom", date(2026, 5, 1), date(2026, 5, 15))
    assert name == "Потенциальные_2026-05-01_15.xlsx"
