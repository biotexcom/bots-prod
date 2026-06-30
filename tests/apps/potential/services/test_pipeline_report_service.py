from __future__ import annotations

import io
from datetime import UTC, date, datetime
from typing import Any
from unittest.mock import AsyncMock

import openpyxl
import pytest

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ProgramType
from apps.potential.models.report import ReportContactRow
from apps.potential.services.pipeline_report_service import (
    ManagerCounts,
    PipelineReportService,
)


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

    from apps.potential.errors import ReportBuildError

    repo = AsyncMock()
    repo.get_report_contacts.side_effect = asyncpg.PostgresError("db down")
    svc = PipelineReportService(report_repo=repo, events_repo=AsyncMock())
    with pytest.raises(ReportBuildError):
        await svc.build_file(date(2026, 6, 1), date(2026, 6, 15), kind="this_month")


@pytest.mark.asyncio
async def test_compact_data_db_error_is_wrapped() -> None:
    import asyncpg

    from apps.potential.errors import ReportBuildError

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
    from libs.core.i18n import _lang_var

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


# --- Part A: compact_counts — ready per-manager stage counts for the assistant


def _c(cid: int, name: str, mgr: str, status: str = "hot") -> ReportContactRow:
    return ReportContactRow(
        id=cid,
        name=name,
        source=None,
        program_type=None,
        pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
        assigned_to=100 + cid,
        status=status,
        manager_name=mgr,
    )


def _e(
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


def _svc(
    contacts: list[ReportContactRow],
    events: dict[int, list[CandidateEvent]],
    roster: list[str],
) -> PipelineReportService:
    repo = AsyncMock()
    repo.get_report_contacts.return_value = contacts
    repo.get_active_manager_names.return_value = roster
    evrepo = AsyncMock()
    evrepo.get_batch_for_contacts.return_value = events
    return PipelineReportService(report_repo=repo, events_repo=evrepo)


@pytest.mark.asyncio
async def test_compact_counts_now_one_bucket_per_active_girl() -> None:
    contacts = [_c(1, "Лола", "Aynura"), _c(2, "Дина", "Aynura")]
    events = {
        1: [
            _e(1, 1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
            _e(
                2,
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "analysis", "appointment_date": "2026-06-20"},
                2,
            ),
        ],
        2: [_e(3, 2, EventType.ADDED_TO_PIPELINE, {"disposition": "thinking"}, 1)],
    }
    svc = _svc(contacts, events, ["Aynura"])
    out = await svc.compact_counts(date(2026, 6, 1), date(2026, 6, 15))
    assert isinstance(out["Aynura"], ManagerCounts)
    # Лола → 🧪 analyses, Дина → 🆕 ; each counted once.
    assert out["Aynura"].now == {"🧪": 1, "🆕": 1}
    # No per-girl chains leak into the counts payload.
    assert "girls" not in out["Aynura"].period


@pytest.mark.asyncio
async def test_compact_counts_zero_girl_manager_in_roster_is_zero_filled() -> None:
    svc = _svc([], {}, ["Aynura", "Kamola"])
    out = await svc.compact_counts(date(2026, 6, 1), date(2026, 6, 15))
    assert set(out) == {"Aynura", "Kamola"}
    assert out["Aynura"].now == {}
    # period funnel row is present and zero-filled (Конв. shows «—»).
    assert out["Aynura"].period  # non-empty dict of zeros
    assert "Менеджер" not in out["Aynura"].period


@pytest.mark.asyncio
async def test_compact_counts_includes_manager_absent_from_roster() -> None:
    # A deactivated manager dropped from the roster can still hold live girls in
    # the window — she MUST still appear (union of roster | grouped), else her
    # girls vanish from the counts. Kills a mutant that lists the roster only.
    contacts = [_c(1, "Лола", "Aynura")]
    events = {
        1: [_e(1, 1, EventType.ADDED_TO_PIPELINE, {"disposition": "thinking"}, 1)]
    }
    svc = _svc(contacts, events, [])  # empty roster
    out = await svc.compact_counts(date(2026, 6, 1), date(2026, 6, 15))
    assert "Aynura" in out
    assert out["Aynura"].now == {"🆕": 1}


@pytest.mark.asyncio
async def test_compact_counts_aggregates_two_girls_at_same_stage() -> None:
    # Two girls at the SAME bucket aggregate to a count of 2 — the whole point of
    # the tool. 2 is the first value that distinguishes counting (Counter += 1)
    # from set membership; kills a mutant that overwrites instead of increments.
    contacts = [_c(1, "Лола", "Aynura"), _c(2, "Дина", "Aynura")]
    sched = {"kind": "analysis", "appointment_date": "2026-06-20"}
    events = {
        1: [
            _e(1, 1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
            _e(2, 1, EventType.ACTION_SCHEDULED, sched, 2),
        ],
        2: [
            _e(3, 2, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
            _e(4, 2, EventType.ACTION_SCHEDULED, sched, 2),
        ],
    }
    svc = _svc(contacts, events, ["Aynura"])
    out = await svc.compact_counts(date(2026, 6, 1), date(2026, 6, 15))
    assert out["Aynura"].now == {"🧪": 2}


@pytest.mark.asyncio
async def test_compact_counts_idle_girl_counted_as_idle_label() -> None:
    # A girl whose only open step closed (period started, nothing new) is IDLE →
    # the 💤 standalone label, not a funnel stage. Kills a mutant that routes the
    # IDLE bucket through funnel_label instead of idle_label.
    contacts = [_c(1, "Озода", "Aynura")]
    events = {
        1: [
            _e(1, 1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
            _e(
                2,
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-06-03"},
                2,
            ),
            _e(
                3,
                1,
                EventType.ACTION_COMPLETED,
                {"reason_code": "period_started", "period_date": "2026-06-03"},
                3,
            ),
        ]
    }
    svc = _svc(contacts, events, ["Aynura"])
    out = await svc.compact_counts(date(2026, 6, 1), date(2026, 6, 15))
    assert out["Aynura"].now == {"💤": 1}


@pytest.mark.asyncio
async def test_compact_counts_zero_fill_conv_is_dash_stages_are_zero() -> None:
    # The zero-filled funnel row distinguishes the conversion column («—») from
    # the numeric stage columns (0). Kills a mutant that flips the conv check.
    svc = _svc([], {}, ["Aynura"])
    out = await svc.compact_counts(date(2026, 6, 1), date(2026, 6, 15))
    period = out["Aynura"].period
    assert period["Зашло"] == 0  # a numeric stage column is zero
    assert period["Конв."] == "—"  # conversion of nothing is «—», not 0


@pytest.mark.asyncio
async def test_compact_counts_period_matches_summary_funnel_row() -> None:
    contacts = [_c(1, "Лола", "Aynura")]
    events = {
        1: [_e(1, 1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1)]
    }
    svc = _svc(contacts, events, ["Aynura"])
    out = await svc.compact_counts(date(2026, 6, 1), date(2026, 6, 15))
    # Зашло = 1 for the girl added in the window.
    assert out["Aynura"].period["Зашло"] == 1


def test_filename_single_day_form() -> None:
    from apps.potential.services.pipeline_report_service import _filename

    name = _filename("today", date(2026, 6, 15), date(2026, 6, 15))
    assert name == "Потенциальные_2026-06-15.xlsx"


def test_filename_free_text_range_form() -> None:
    from apps.potential.services.pipeline_report_service import _filename

    name = _filename("custom", date(2026, 5, 1), date(2026, 5, 15))
    assert name == "Потенциальные_2026-05-01_15.xlsx"
