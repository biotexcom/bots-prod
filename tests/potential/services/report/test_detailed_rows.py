from __future__ import annotations

from collections.abc import Callable
from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.report import ReportContactRow
from potential.services.report.detailed_rows import build_detail_rows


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
