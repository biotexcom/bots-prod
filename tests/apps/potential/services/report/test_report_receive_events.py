"""Report learns the 1d receive events (§D-4.4): ANALYSES_COLLECTED counts the
funnel 🧪 column, LAB_NO_SHOW marks the no-show, and the ChainBuilder renders
came / no-show / collected / lab-message rows on the ANALYSES block."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.list_page import ContactRow
from apps.potential.models.report import ReportContactRow
from apps.potential.services.report import event_query as eq
from apps.potential.services.report.detailed_rows import build_detail_rows
from apps.potential.services.report.enums import FunnelColumn
from apps.potential.services.report.summary_tables import _funnel_flags
from apps.potential.services.track_state.fold import build_candidate_row

_NOW = date(2026, 6, 15)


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


def _folded(events: list[CandidateEvent]) -> Any:
    contact = ContactRow(
        id=1, name="x", pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC)
    )
    return build_candidate_row(contact, events, now=_NOW)


def test_collected_counts_funnel_analyses_column() -> None:
    win = [
        _ev(
            1,
            EventType.SENT_TO_LAB,
            {"send_id": 5, "appointment_date": "2026-06-10"},
            2,
        ),
        _ev(
            2,
            EventType.ANALYSES_COLLECTED,
            {"send_id": 5, "collected_on": "2026-06-12", "deviations": []},
            12,
        ),
    ]
    flags = _funnel_flags(win, _folded(win))
    assert flags[FunnelColumn.ANALYSES] is True


def test_lab_no_show_counts_as_no_show() -> None:
    evs = [_ev(1, EventType.LAB_NO_SHOW, {"send_id": 5, "on_date": "2026-06-11"}, 11)]
    assert eq.cancelled(evs, "no_show") is True
    # other reasons stay untouched
    assert eq.cancelled(evs, "period_cancelled") is False


def _detail_rows(
    make_report_contact: Callable[..., ReportContactRow],
    events: list[CandidateEvent],
) -> list[Any]:
    contact = make_report_contact(id=1, name="Лола", program_type="surrogate")
    return build_detail_rows(contact, events, now=_NOW)


def test_chain_came_subrow_and_collected_close(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    evs = [
        _ev(
            1,
            EventType.SENT_TO_LAB,
            {"send_id": 5, "appointment_date": "2026-06-10"},
            2,
        ),
        _ev(2, EventType.LAB_CAME, {"send_id": 5, "came_on": "2026-06-10"}, 10),
        _ev(
            3,
            EventType.ANALYSES_COLLECTED,
            {"send_id": 5, "collected_on": "2026-06-12", "deviations": []},
            12,
        ),
    ]
    rows = _detail_rows(make_report_contact, evs)
    actions = [r.action for r in rows]
    assert any("Анализы" in a for a in actions)
    assert any("пришла" in a for a in actions)  # the came sub-row
    # Report shape (module header): the live status + close sit on the
    # block's LAST row — here the came sub-row; the main line keeps «—».
    came_row = next(r for r in rows if "пришла" in r.action)
    assert came_row.status == "🟢"  # collected closes OK
    assert came_row.closed == "12.06"


def test_chain_lab_no_show_closes_fail(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    evs = [
        _ev(
            1,
            EventType.SENT_TO_LAB,
            {"send_id": 5, "appointment_date": "2026-06-10"},
            2,
        ),
        _ev(2, EventType.LAB_NO_SHOW, {"send_id": 5, "on_date": "2026-06-11"}, 11),
    ]
    rows = _detail_rows(make_report_contact, evs)
    main = next(r for r in rows if "Анализы" in r.action)
    assert main.status == "❌"
    assert main.closed == "11.06"


def test_chain_lab_message_subrow(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    evs = [
        _ev(
            1,
            EventType.SENT_TO_LAB,
            {"send_id": 5, "appointment_date": "2026-06-10"},
            2,
        ),
        _ev(
            2,
            EventType.LAB_MESSAGE,
            {
                "direction": "lab",
                "section": "analyses",
                "send_id": 5,
                "text_ru": "Придёт завтра утром",
            },
            10,
        ),
    ]
    rows = _detail_rows(make_report_contact, evs)
    sub = [r for r in rows if "сообщение" in r.action]
    assert sub, [r.action for r in rows]
    assert "Придёт завтра утром" in sub[0].full_text
