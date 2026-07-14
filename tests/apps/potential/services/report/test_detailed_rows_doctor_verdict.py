"""ф5 §4.9 (K-1 sweep): DOCTOR_VERDICT closes the report's 🥼 block; the
funnel counts stage-reach at DISPATCH — a verdict adds no column (pinned)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.report import ReportContactRow
from apps.potential.services.report.detailed_rows import build_detail_rows
from apps.potential.services.report.enums import StatusGlyph
from apps.potential.services.report.summary_tables import build_summary_tables

_WINDOW = (date(2026, 6, 1), date(2026, 6, 15))
_NOW = date(2026, 6, 15)


def _sent(duty: str = "surrogate_verdict") -> CandidateEvent:
    return CandidateEvent(
        id=1,
        contact_id=1,
        event_type=EventType.SENT_TO_DOCTOR,
        payload={"duty": duty, "round_no": 1, "slots": []},
        created_at=datetime(2026, 6, 10, tzinfo=UTC),
        created_by=0,
    )


def _verdict(kind: str, *, duty: str = "surrogate_verdict") -> CandidateEvent:
    return CandidateEvent(
        id=2,
        contact_id=1,
        event_type=EventType.DOCTOR_VERDICT,
        payload={
            "duty": duty,
            "kind": kind,
            "motivation": "инфекция — трихомониаз",
            "round_no": 1,
        },
        created_at=datetime(2026, 6, 12, tzinfo=UTC),
        created_by=555,
    )


def test_approved_verdict_closes_the_doctor_block_green(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    contact = make_report_contact(id=1, name="Лола")
    rows = build_detail_rows(contact, [_sent(), _verdict("approved")], now=_NOW)
    doctor_rows = [r for r in rows if "🥼" in r.action]
    assert len(doctor_rows) == 1
    assert doctor_rows[0].status == StatusGlyph.OK
    assert doctor_rows[0].closed == "12.06"


def test_rejected_verdict_closes_red_with_motivation(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    contact = make_report_contact(id=1, name="Лола")
    rows = build_detail_rows(contact, [_sent(), _verdict("rejected")], now=_NOW)
    doctor_rows = [r for r in rows if "🥼" in r.action]
    assert doctor_rows[0].status == StatusGlyph.REJECT
    assert doctor_rows[0].full_text == "инфекция — трихомониаз"


def test_donor_verdict_closes_the_doctor_2_block(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    contact = make_report_contact(id=1, name="Лола")
    rows = build_detail_rows(
        contact,
        [_sent("donor_verdict"), _verdict("approved", duty="donor_verdict")],
        now=_NOW,
    )
    doctor2_rows = [r for r in rows if "🥼🥼" in r.action]
    assert len(doctor2_rows) == 1
    assert doctor2_rows[0].status == StatusGlyph.OK


def test_funnel_unchanged_by_the_verdict(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    # summary_tables counts stage-reach at DISPATCH — the verdict alone must
    # change NO column vs the dispatch-only window (the NO-CHANGE pin).
    contact = make_report_contact(id=1, manager_name="Сабина")
    dispatch_only = build_summary_tables(
        {"Сабина": [(contact, [_sent()])]}, window=_WINDOW
    )
    with_verdict = build_summary_tables(
        {"Сабина": [(contact, [_sent(), _verdict("approved")])]}, window=_WINDOW
    )
    assert with_verdict.funnel.rows == dispatch_only.funnel.rows
    assert with_verdict.failures.rows == dispatch_only.failures.rows
