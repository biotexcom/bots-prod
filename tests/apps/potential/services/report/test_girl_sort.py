"""Girl ordering within a manager sheet (owner order 2026-06-15):
flown → active by furthest stage (overdue first) → fresh → idle → exits."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.report import ReportContactRow
from apps.potential.services.report.contact_fold import fold_report_contact
from apps.potential.services.report.enums import FunnelColumn
from apps.potential.services.report.girl_sort import (
    _RANK_TO_FUNNEL,
    NowBucket,
    now_bucket,
    sort_report_items,
)

type _Item = tuple[ReportContactRow, list[CandidateEvent]]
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


def _entered(eid: int = 1) -> CandidateEvent:
    return _ev(eid, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1)


def _flown_girl(make: Callable[..., ReportContactRow]) -> _Item:
    c = make(id=1, name="Flown")
    return c, [
        _entered(),
        _ev(2, EventType.CONTACT_JOINED_PROGRAM, {"reason_code": "joined"}, 10),
    ]


def _active_doctor2(make: Callable[..., ReportContactRow]) -> _Item:
    c = make(id=2, name="Doc2")
    return c, [
        _entered(),
        _ev(
            3,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-06-25"},
            2,
        ),
    ]


def _active_period(make: Callable[..., ReportContactRow]) -> _Item:
    c = make(id=3, name="Period")
    return c, [
        _entered(),
        _ev(
            5,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-06-25"},
            2,
        ),
    ]


def _idle_period(make: Callable[..., ReportContactRow]) -> _Item:
    # Period scheduled then started (closed), nothing open → idle, furthest = 🌙.
    c = make(id=20, name="IdlePeriod")
    return c, [
        _entered(),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-06-05"},
            2,
        ),
        _ev(
            3,
            EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-06-05"},
            5,
        ),
    ]


def _active_other(make: Callable[..., ReportContactRow]) -> _Item:
    # 🔖 Other — a lower furthest stage than 🌙 period.
    c = make(id=21, name="Other")
    return c, [
        _entered(),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "other", "end_date": "2026-06-20"},
            2,
        ),
    ]


def test_idle_stays_in_its_stage_but_below_active(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    # The idle period girl keeps her 🌙 place (above the 🔖 Other girl), but sits
    # BELOW the active period girl — not exiled to the very bottom.
    items = [
        _active_other(make_report_contact),
        _idle_period(make_report_contact),
        _active_period(make_report_contact),
    ]
    assert _order(items) == ["Period", "IdlePeriod", "Other"]


def _fresh(make: Callable[..., ReportContactRow]) -> _Item:
    return make(id=4, name="Fresh"), [_entered()]


def _archived(make: Callable[..., ReportContactRow]) -> _Item:
    c = make(id=5, name="Arch", status="archived")
    return c, [_entered(), _ev(6, EventType.CONTACT_ARCHIVED, {}, 8)]


def _order(items: list[_Item]) -> list[str]:
    return [c.name or "" for c, _ in sort_report_items(items, now=_NOW)]


def test_flown_first_then_active_by_stage_then_fresh_then_archived(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    items = [
        _archived(make_report_contact),
        _fresh(make_report_contact),
        _active_period(make_report_contact),
        _flown_girl(make_report_contact),
        _active_doctor2(make_report_contact),
    ]
    assert _order(items) == ["Flown", "Doc2", "Period", "Fresh", "Arch"]


def test_active_doctor2_outranks_active_period(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    # furthest stage wins: 🥼🥼 doctor 2 above 🌙 period.
    items = [_active_period(make_report_contact), _active_doctor2(make_report_contact)]
    assert _order(items) == ["Doc2", "Period"]


def test_overdue_active_above_on_time_in_same_stage(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    on_time = (
        make_report_contact(id=10, name="OnTime"),
        [
            _entered(),
            _ev(
                2,
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-06-25"},
                2,
            ),
        ],
    )
    overdue = (
        make_report_contact(id=11, name="Overdue"),
        [
            _entered(),
            _ev(
                2,
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-06-05"},
                2,
            ),
        ],
    )
    assert _order([on_time, overdue]) == ["Overdue", "OnTime"]


def test_rank_to_funnel_covers_every_open_stage_rank() -> None:
    # Drift-lock: _furthest_stage_rank returns 0..8 for a girl with any visible
    # stage (rank 9 = nothing reached = NEW/IDLE, handled before the map). If a
    # new stage is inserted, this fails until the map is updated.
    assert set(_RANK_TO_FUNNEL) == set(range(9))


def _bucket(
    contact: ReportContactRow,
    events: list[CandidateEvent],
    now: date = _NOW,
) -> FunnelColumn | NowBucket | None:
    folded = fold_report_contact(contact, events, now)
    return now_bucket((contact, events), folded)


def test_now_bucket_fresh_girl_is_new(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    contact = make_report_contact(id=1, name="Дина")
    events = [_ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "thinking"}, day=1)]
    assert _bucket(contact, events) is FunnelColumn.NEW


def test_now_bucket_idle_girl_is_idle_sentinel(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    # Closed period, nothing new open → IDLE → 💤 (NOT a FunnelColumn).
    contact = make_report_contact(id=2, name="Озода")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-06-03"},
            day=2,
        ),
        _ev(
            3,
            EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-06-03"},
            day=3,
        ),
    ]
    assert _bucket(contact, events) is NowBucket.IDLE


def test_now_bucket_active_stage_maps_to_furthest_funnel_column(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    # Open analyses (nothing further) → 🧪 = FunnelColumn.ANALYSES.
    contact = make_report_contact(id=3, name="Азиза")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-20"},
            day=2,
        ),
    ]
    assert _bucket(contact, events) is FunnelColumn.ANALYSES


def test_now_bucket_excludes_exited_girls(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    # A returned-to-calling girl is GONE → not in any `now` bucket.
    contact = make_report_contact(id=4, name="Ушла")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(
            2,
            EventType.CONTACT_RETURNED_TO_QUEUE,
            {"reason_code": "no_contact"},
            day=7,
        ),
    ]
    assert _bucket(contact, events) is None


def test_now_bucket_excludes_flown_girl(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    # A girl who already FLEW is the win, not "currently at ✈️" — she must NOT
    # count in the `now` snapshot (else "how many on the flight now" inflates by
    # the already-departed). Kills a mutant that keeps _FLOWN as a now bucket.
    contact, events = _flown_girl(make_report_contact)
    assert _bucket(contact, events) is None


def test_now_bucket_excludes_archived_girl(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    # Archived = exited → no current stage. Kills a mutant that keeps _ARCHIVED.
    contact, events = _archived(make_report_contact)
    assert _bucket(contact, events) is None


def test_now_bucket_excludes_rejected_girl(
    make_report_contact: Callable[..., ReportContactRow],
) -> None:
    # A doctor-rejected girl folds to CardMode.REJECTED → _ARCHIVED tier → exited.
    # The docstring promises "rejected" is excluded; kills a mutant that drops the
    # REJECTED clause from _tier (she would otherwise count at her furthest stage).
    contact = make_report_contact(id=6, name="Реджект")
    events = [_entered(), _ev(2, EventType.CONTACT_REJECTED, {}, day=8)]
    assert _bucket(contact, events) is None
