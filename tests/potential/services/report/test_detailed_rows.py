from __future__ import annotations

import dataclasses
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.models.report import ReportContactRow
from potential.services.report.detailed_rows import RowOut, build_detail_rows
from potential.services.report.display_tokens import COLUMN_COUNT


def test_rowout_field_count_matches_column_count() -> None:
    # The detailed sheet column order lives in 4 places (RowOut, rows_to_cells,
    # column_headers, COLUMN_COUNT) — lock the count so a reorder can't silently
    # misalign cells.
    assert len(dataclasses.fields(RowOut)) == COLUMN_COUNT


def _ev(
    eid: int, etype: EventType, payload: dict[str, Any], day: int
) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=1,
        event_type=etype,
        payload=payload,
        created_at=datetime(2026, 6, day, tzinfo=UTC),
        created_by=1,
    )


def test_closed_period_row_is_green(
    make_report_contact: Callable[..., ReportContactRow],
    ev_period_closed: list[CandidateEvent],
) -> None:
    contact = make_report_contact(id=1, name="Лола", program_type="surrogate")
    rows = build_detail_rows(contact, ev_period_closed, now=date(2026, 6, 15))
    first = rows[0]
    assert first.action == "🌙 Месячные"
    assert first.status == "🟢"
    assert first.full_text == "—"
    assert first.name.endswith("Лола")
    assert first.source == "📞 Обзвон"
    assert first.entry == "🟢 Хочет в программу"
    assert first.closed == "05.06"  # close date renders, never «?»


def test_overdue_open_analyses_shows_orange_with_days(
    make_report_contact: Callable[..., ReportContactRow],
    ev_analyses_overdue: list[CandidateEvent],
) -> None:
    contact = make_report_contact(id=2, name="Азиза")
    rows = build_detail_rows(contact, ev_analyses_overdue, now=date(2026, 6, 15))
    analyses = next(r for r in rows if r.action.startswith("🧪"))
    assert analyses.status.startswith("🟠")


def test_donor_reject_is_red_not_global_stop(
    make_report_contact: Callable[..., ReportContactRow],
    ev_donor_reject: list[CandidateEvent],
) -> None:
    contact = make_report_contact(id=3, name="Малика", program_type="surrogate_donor")
    rows = build_detail_rows(contact, ev_donor_reject, now=date(2026, 6, 15))
    doc2 = next(r for r in rows if r.action.startswith("🥼🥼"))
    assert doc2.status == "🔴"
    # NOT a global stop: program column still shows the stored surrogate_donor
    assert rows[0].program == "🤰🥚 Сурмама + донор"
    assert doc2.full_text != "—"  # donor_full_ru rendered (FIX #6)


def test_reschedule_subrow_due_resolved_from_alt_date_key(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    # FIX #2: a reschedule carries the new date under `new_appointment_date`;
    # _resolve_date scans all date keys so the moved row shows a real date, not «?».
    contact = make_report_contact(id=4, name="Сабина")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-03"},
            2,
        ),
        _ev(
            3,
            EventType.ACTION_EXTENDED,
            {"previous_event_id": 2, "new_appointment_date": "2026-06-09"},
            5,
        ),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    moved = next(r for r in rows if r.action.startswith("↳"))
    assert moved.due == "09.06"


def test_returned_girl_has_no_idle_flag(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    # A returned-to-calling girl folds to "no open step" (looks idle) but she
    # LEFT — no 💤 flag on her name.
    contact = make_report_contact(id=5, name="Возвращённая")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-06-05"},
            2,
        ),
        _ev(3, EventType.ACTION_CANCELLED, {"reason_code": "period_cancelled"}, 6),
        _ev(4, EventType.CONTACT_RETURNED_TO_QUEUE, {"reason_code": "no_contact"}, 7),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert "💤" not in rows[0].name
    assert any("обзвон" in r.action.lower() for r in rows)  # the ↩ exit row shows


# --- B2.1: ACTION_SCHEDULED kinds (coke / doctor_1st / treatment / other)


def test_scheduled_coke_doctor1_treatment_other_actions(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    contact = make_report_contact(id=30, name="Стадии")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-06-01"},
            2,
        ),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert any(r.action == "💊 КОК" for r in rows)

    contact = make_report_contact(id=31, name="Док1")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-20"},
            2,
        ),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert any(r.action == "🥼 Врач 1" for r in rows)

    contact = make_report_contact(id=32, name="Лечение")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-25", "full_ru": "курс"},
            2,
        ),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert any(r.action == "🤒 Лечение" for r in rows)

    contact = make_report_contact(id=33, name="Другое")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "other", "end_date": "2026-06-25", "full_ru": "что-то"},
            2,
        ),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert any(r.action == "🔖 Другое" for r in rows)


# --- B2.2: COKE day-math + 🟡/🟠 open boundary + COKE_EXTENDED subrow


def test_coke_day_total_and_open_status(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    contact = make_report_contact(id=34, name="Кок")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-06-01"},
            1,
        ),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    coke = next(r for r in rows if r.action == "💊 КОК")
    assert coke.start == "01.06"
    assert coke.day.endswith("/21")  # 21×(1+0)
    assert coke.status in ("🟡", "🟠")  # open → live status


def test_coke_extended_adds_prolong_subrow(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    contact = make_report_contact(id=35, name="КокПрод")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-06-01"},
            1,
        ),
        _ev(3, EventType.COKE_EXTENDED, {"full_ru": "+21"}, 5),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert any(r.action.startswith("↳") for r in rows)


# --- B2.3: ACTION_CANCELLED reason dispatch (close status per reason)


def test_cancelled_reasons_status(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    cases = [
        # (reason_code, extra_payload, expected_icon, expected_status)
        (
            "stopped_coke",
            {"auto_trigger": "dif_injected", "stop_date": "2026-06-10"},
            "💊 КОК",
            "🟢",
        ),
        ("stopped_coke", {"stop_date": "2026-06-10", "full_ru": "сама"}, "💊 КОК", "❌"),
        ("not_treated", {"full_ru": "не лечилась"}, "🤒 Лечение", "❌"),
        ("treatment_completed", {"completion_date": "2026-06-10"}, "🤒 Лечение", "🟢"),
        ("other_cancelled", {"cancel_date": "2026-06-10", "full_ru": "отмена"}, "🔖 Другое", "❌"),
    ]
    sched = {
        "💊 КОК": {"kind": "coke_course", "start_date": "2026-06-01"},
        "🤒 Лечение": {"kind": "treatment", "end_date": "2026-06-25", "full_ru": "курс"},
        "🔖 Другое": {"kind": "other", "end_date": "2026-06-25", "full_ru": "x"},
    }
    for i, (reason, extra, icon, status) in enumerate(cases):
        contact = make_report_contact(id=40 + i, name=f"C{i}")
        events = [
            _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
            _ev(2, EventType.ACTION_SCHEDULED, sched[icon], 2),
            _ev(3, EventType.ACTION_CANCELLED, {"reason_code": reason, **extra}, 10),
        ]
        rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
        row = next(r for r in rows if r.action == icon)
        assert row.status == status, (reason, row.status)
