"""Golden-snapshot contract (design §7.1.1): the .xlsx is byte-for-content
identical across the Part A refactor. Baseline captured from CURRENT code BEFORE
any refactor; ANY drift fails. Captured per language (locks RU AND UZ strings)."""

from __future__ import annotations

import io
import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import openpyxl
import pytest

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ProgramType
from apps.potential.models.report import ReportContactRow
from apps.potential.services.pipeline_report_service import PipelineReportService
from libs.core.i18n import _lang_var

_BASELINE_DIR = Path(__file__).parent


def _ev(
    eid: int, etype: EventType, payload: dict[str, Any], day: int, contact_id: int = 1
) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=contact_id,
        event_type=etype,
        payload=payload,
        created_at=datetime(2026, 6, day, tzinfo=UTC),
        created_by=1,
    )


def _contact(
    cid: int,
    name: str,
    mgr: str,
    *,
    program: str | None = "surrogate",
    status: str = "hot",
    source: str | None = None,
) -> ReportContactRow:
    return ReportContactRow(
        id=cid,
        name=name,
        source=source,
        program_type=ProgramType(program) if program else None,
        pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
        assigned_to=100 + cid,
        status=status,
        manager_name=mgr,
    )


def _fixture() -> tuple[list[ReportContactRow], dict[int, list[CandidateEvent]]]:
    contacts = [
        _contact(1, "Лола", "Сабина"),  # active open period
        _contact(2, "Гуля", "Сабина"),  # flown (joined)
        _contact(3, "Нилу", "Сабина", status="archived"),  # archived exit
        _contact(4, "Зухра", "Камола"),  # analyses repeat (retake)
        _contact(5, "Феруза", "Камола"),  # donor reject
        _contact(6, "Озода", "Камола"),  # idle (closed period, nothing open)
        _contact(7, "Дина", "Камола", program=None),  # 🆕 fresh, no program
    ]
    events = {
        1: [
            _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 1),
            _ev(
                2,
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-06-08"},
                2,
                1,
            ),
        ],
        2: [
            _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 2),
            _ev(2, EventType.CONTACT_JOINED_PROGRAM, {"reason_code": "joined"}, 10, 2),
        ],
        3: [
            _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 3),
            _ev(
                2,
                EventType.CONTACT_ARCHIVED,
                {
                    "criteria_matched": "5 misses",
                    "full_ru": "Архив: не отвечает",
                    "full_uz": "Arxiv: javob bermaydi",
                },
                9,
                3,
            ),
        ],
        4: [
            _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 4),
            _ev(
                2,
                EventType.ACTION_SCHEDULED,
                {"kind": "analysis", "appointment_date": "2026-06-03"},
                2,
                4,
            ),
            _ev(3, EventType.ANALYSIS_SUBMITTED, {"submitted_at": "2026-06-03"}, 3, 4),
            _ev(
                4,
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "analysis",
                    "appointment_date": "2026-06-09",
                    "is_retake": True,
                },
                5,
                4,
            ),
        ],
        5: [
            _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 5),
            _ev(
                2,
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_2nd", "scheduled_date": "2026-06-04"},
                2,
                5,
            ),
            _ev(
                3,
                EventType.ANALYSIS_DONOR_RESULT,
                {
                    "verdict": "rejected",
                    "previous_event_id": 2,
                    "donor_full_ru": "Не подходит как донор",
                    "donor_full_uz": "Donor sifatida mos emas",
                },
                6,
                5,
            ),
        ],
        6: [
            _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 6),
            _ev(
                2,
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-06-03"},
                2,
                6,
            ),
            _ev(
                3,
                EventType.ACTION_COMPLETED,
                {"reason_code": "period_started", "period_date": "2026-06-03"},
                3,
                6,
            ),
        ],
        7: [
            _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "thinking"}, 1, 7),
        ],
    }
    return contacts, events


async def _build(lang: str) -> bytes:
    contacts, events = _fixture()
    repo = AsyncMock()
    repo.get_report_contacts.return_value = contacts
    evrepo = AsyncMock()
    evrepo.get_batch_for_contacts.return_value = events
    svc = PipelineReportService(report_repo=repo, events_repo=evrepo)
    token = _lang_var.set(lang)
    try:
        report = await svc.build_file(
            date(2026, 6, 1), date(2026, 6, 10), kind="custom"
        )
    finally:
        _lang_var.reset(token)
    assert report is not None
    return report.data


def _snapshot(data: bytes) -> dict[str, Any]:
    wb = openpyxl.load_workbook(io.BytesIO(data))
    out: dict[str, Any] = {}
    for ws in wb.worksheets:
        rows = []
        for row in ws.iter_rows():
            rows.append(
                [
                    {
                        "v": "" if c.value is None else str(c.value),
                        "b": bool(c.font.bold),
                        "fill": (
                            c.fill.fgColor.rgb
                            if c.fill and c.fill.patternType
                            else None
                        ),
                        "wrap": bool(c.alignment.wrap_text),
                    }
                    for c in row
                ]
            )
        out[ws.title] = rows
    return out


@pytest.mark.parametrize("lang", ["ru", "uz"])
async def test_report_golden(lang: str) -> None:
    snap = _snapshot(await _build(lang))
    baseline_path = _BASELINE_DIR / f"report_golden_{lang}.json"
    if not baseline_path.exists():  # capture mode — first run writes the baseline
        baseline_path.write_text(
            json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        pytest.skip(f"captured baseline {baseline_path.name}; re-run to assert")
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    assert snap == baseline
