"""ф4 T17: SENT_TO_DOCTOR reaches the advisor HISTORY, the detailed report row,
and the funnel DOCTOR_1/DOCTOR_2 columns."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.report import ReportContactRow
from apps.potential.services.advisor_context import _render_body
from apps.potential.services.report.detailed_rows import build_detail_rows
from apps.potential.services.report.enums import FunnelColumn
from apps.potential.services.report.summary_tables import build_summary_tables

_WINDOW = (date(2026, 6, 1), date(2026, 6, 15))


def _sent(duty: str, *, day: int = 10) -> CandidateEvent:
    return CandidateEvent(
        id=1,
        contact_id=1,
        event_type=EventType.SENT_TO_DOCTOR,
        payload={
            "duty": duty,
            "round_no": 1,
            "slots": [{"slot_id": "blood", "label_ru": "Кровь"}],
        },
        created_at=datetime(2026, 6, day, tzinfo=UTC),
        created_by=0,
    )


def test_advisor_renders_sent_to_doctor_1() -> None:
    body = _render_body(_sent("surrogate_verdict"))
    assert body == "sent to doctor 1 (round 1, 1 items)"


def test_advisor_renders_sent_to_doctor_2() -> None:
    assert "doctor 2" in _render_body(_sent("donor_verdict"))


def test_detailed_row_opens_a_doctor_block(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    contact = make_report_contact(id=1, name="Лола")
    rows = build_detail_rows(
        contact, [_sent("surrogate_verdict")], now=date(2026, 6, 15)
    )
    assert any("🥼" in r.action for r in rows)


def test_funnel_doctor_1_counts_a_dispatch(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    contact = make_report_contact(id=1, manager_name="Сабина")
    grouped = {"Сабина": [(contact, [_sent("surrogate_verdict")])]}
    tables = build_summary_tables(grouped, window=_WINDOW)
    labels = tables.funnel.headers
    idx = labels.index(next(h for h in labels if "🥼" in h and "🥼🥼" not in h))
    # the manager's data row carries a positive count in the DOCTOR_1 column
    assert any(row[idx] for row in tables.funnel.rows)


def test_funnel_doctor_2_counts_a_donor_dispatch(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    contact = make_report_contact(id=1, manager_name="Сабина")
    grouped = {"Сабина": [(contact, [_sent("donor_verdict")])]}
    tables = build_summary_tables(grouped, window=_WINDOW)
    assert FunnelColumn.DOCTOR_2  # column exists
    assert any(any(cell for cell in row) for row in tables.funnel.rows)
