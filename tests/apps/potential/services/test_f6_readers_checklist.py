"""ф6 T16 readers-checklist (design §4.14): every candidate_events consumer must
tolerate the phase's new payload keys — `verdict_event_id` / `plan_step` on the
conveyor ACTION_SCHEDULED — WITHOUT crashing and without changing its output. The
verdict-plan fold is the ONE reader that reads those keys (T1/T12, by design); the
report rows and summary tables must ignore them entirely.

If any reader here diverges with-vs-without the keys, that is a real finding: the
phase added a payload key some consumer parses strictly (zero new event types is
the design invariant).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ProgramType
from apps.potential.models.report import ReportContactRow
from apps.potential.services.report.detailed_rows import build_detail_rows
from apps.potential.services.report.summary_tables import build_summary_tables
from apps.potential.services.track_state.fold import fold_card_states

_NOW = date(2026, 7, 15)


def _ev(eid: int, etype: str, payload: dict[str, object]) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=1,
        event_type=EventType(etype),
        payload=payload,
        created_at=datetime(2026, 7, 1, tzinfo=UTC),
        created_by=0,
    )


def _sequence(*, stamped: bool) -> list[CandidateEvent]:
    """A cure-first conveyor girl: verdict with a plan, then the treatment
    ACTION_SCHEDULED — with or without the T12 {verdict_event_id, plan_step}."""
    action_payload: dict[str, object] = {
        "kind": "treatment",
        "full_ru": "железо 3 недели",
        "full_uz": "temir 3 hafta",
        "end_date": "2026-08-05",
    }
    if stamped:
        action_payload |= {"verdict_event_id": 5, "plan_step": 1}
    return [
        _ev(1, "added_to_pipeline", {}),
        _ev(
            5,
            "doctor_verdict",
            {
                "duty": "surrogate_verdict",
                "kind": "cure_first",
                "motivation": "низкий гемоглобин",
                "plan": [
                    {
                        "order": 1, "step": "treatment",
                        "text_ru": "железо", "text_uz": "temir", "closing": False,
                    }
                ],
            },
        ),
        _ev(9, "action_scheduled", action_payload),
    ]


def _contact() -> ReportContactRow:
    return ReportContactRow(
        id=1,
        name="Тест",
        source=None,
        program_type=ProgramType.SURROGATE,
        pipeline_added_at=datetime(2026, 7, 1, tzinfo=UTC),
        assigned_to=77,
        status="hot",
        manager_name="М",
    )


def test_fold_card_states_tolerates_the_conveyor_stamps() -> None:
    # The fold must never raise on the extra keys (both branches run clean).
    stamped = fold_card_states(_sequence(stamped=True), now=_NOW)
    plain = fold_card_states(_sequence(stamped=False), now=_NOW)
    # Every track EXCEPT the verdict plan is identical — the stamp only marks the
    # plan step started (T12), it changes nothing else.
    assert stamped.treatment == plain.treatment
    assert stamped.doctor_1st == plain.doctor_1st
    assert stamped.period == plain.period


def test_report_detail_rows_ignore_the_conveyor_stamps() -> None:
    contact = _contact()
    stamped = build_detail_rows(contact, _sequence(stamped=True), now=_NOW)
    plain = build_detail_rows(contact, _sequence(stamped=False), now=_NOW)
    assert stamped == plain


def test_summary_tables_ignore_the_conveyor_stamps() -> None:
    window = (date(2026, 6, 1), date(2026, 8, 31))
    contact = _contact()
    grouped_stamped = {"М": [(contact, _sequence(stamped=True))]}
    grouped_plain = {"М": [(contact, _sequence(stamped=False))]}
    stamped = build_summary_tables(grouped_stamped, window=window)
    plain = build_summary_tables(grouped_plain, window=window)
    assert stamped == plain
