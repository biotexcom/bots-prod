"""tests/potential/services/track_state/test_compute_analyses.py"""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.track_state.compute_analyses import compute_analyses

_NOW = date(2026, 5, 25)


def _ev(
    event_type: EventType,
    payload: dict[str, object],
    *,
    ev_id: int = 1,
    created_at: datetime | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=100,
        event_type=event_type,
        payload=payload,
        created_at=created_at or datetime(2026, 5, 18, tzinfo=UTC),
        created_by=1,
    )


def test_no_events_returns_empty() -> None:
    assert compute_analyses([], now=_NOW).kind == TrackBStageKind.EMPTY


def test_action_scheduled_analysis() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=42,
        )
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.appointment_date == date(2026, 5, 25)
    assert result.is_retake is False
    assert result.extension_count == 0
    assert result.appointment_event_id == 42


def test_appointment_event_id_cleared_on_close() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-05-25"},
            ev_id=2,
            created_at=datetime(2026, 5, 25, tzinfo=UTC),
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.appointment_event_id is None


def test_reschedule_overwrites_full_text() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_appointment_date": "2026-06-01",
                "full_ru": "Заболела",
                "full_uz": "Kasal",
            },
            ev_id=2,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.appointment_date == date(2026, 6, 1)
    assert result.extension_count == 1
    assert result.full_ru == "Заболела"


def test_reschedule_keeps_appointment_event_id_live() -> None:
    # Prod bug (Aynura, Мирзаева Фаридахон 2026-06-19): after a 📅 Перенести
    # reschedule the analyses stage stayed ACTIVE so 🟢 Сдала / ❌ Не пришла /
    # 📅 Перенести kept rendering, but the new state dropped
    # appointment_event_id (model default None) → every button's on_entry read
    # `card.analyses.appointment_event_id is None` and returned silently. The
    # value must survive a reschedule AND stay accepted by the schedule chain.
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_appointment_date": "2026-06-01",
                "full_ru": "Не с кем оставить ребёнка",
                "full_uz": "Bola qoldirishga odam yo'q",
            },
            ev_id=2,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.appointment_event_id is not None
    # Feeding it back as the next event's previous_event_id must close cleanly.
    submitted = compute_analyses(
        [
            *events,
            _ev(
                EventType.ANALYSIS_SUBMITTED,
                {
                    "previous_event_id": result.appointment_event_id,
                    "submitted_at": "2026-06-01",
                },
                ev_id=3,
                created_at=datetime(2026, 6, 1, tzinfo=UTC),
            ),
        ],
        now=_NOW,
    )
    assert submitted.kind == TrackBStageKind.CLOSED_SUCCESS


def test_double_reschedule_overwrites_previous() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_appointment_date": "2026-06-01",
                "full_ru": "Заболела",
                "full_uz": "K",
            },
            ev_id=2,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 2,
                "new_appointment_date": "2026-06-08",
                "full_ru": "Ещё не выздоровела",
                "full_uz": "H",
            },
            ev_id=3,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.extension_count == 2
    assert result.full_ru == "Ещё не выздоровела"
    assert result.appointment_date == date(2026, 6, 8)


def test_analysis_submitted_closes_success() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-05-25"},
            ev_id=2,
            created_at=datetime(2026, 5, 25, tzinfo=UTC),
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.submitted_at == date(2026, 5, 25)
    assert result.closed_at == date(2026, 5, 25)


def test_cancel_no_show() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {"reason_code": "no_show", "full_ru": "Не пришла", "full_uz": "Kelmadi"},
            ev_id=2,
            created_at=datetime(2026, 6, 1, tzinfo=UTC),
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert result.closed_at == date(2026, 6, 1)
    assert result.full_ru == "Не пришла"


def test_cancel_no_show_with_cancel_date() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {
                "reason_code": "no_show",
                "cancel_date": "2026-06-15",
                "full_ru": "Не пришла",
                "full_uz": "Kelmadi",
            },
            ev_id=2,
            created_at=datetime(2026, 6, 1, tzinfo=UTC),
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert result.closed_at == date(2026, 6, 15)


def test_cycle_reset_after_closed() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-05-25"},
            ev_id=2,
        ),
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-10"},
            ev_id=3,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.appointment_date == date(2026, 6, 10)
    assert result.extension_count == 0
    assert result.full_ru == ""


def test_closed_success_preserves_full_text() -> None:
    """S44: ANALYSIS_SUBMITTED preserves full_ru/full_uz from prior reschedule."""
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_appointment_date": "2026-05-28",
                "full_ru": "Не нашла машину — приедет позже",
                "full_uz": "Mashina topmadi — keyin keladi",
            },
            ev_id=2,
        ),
        _ev(
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 2, "submitted_at": "2026-05-28"},
            ev_id=3,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.full_ru == "Не нашла машину — приедет позже"
    assert result.full_uz == "Mashina topmadi — keyin keladi"


def test_contact_rejected_closes_active() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.CONTACT_REJECTED,
            {},
            ev_id=2,
            created_at=datetime(2026, 5, 22, tzinfo=UTC),
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.closed_at == date(2026, 5, 22)
    assert result.appointment_date == date(2026, 5, 25)


def test_contact_rejected_skips_already_closed() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-05-25"},
            ev_id=2,
            created_at=datetime(2026, 5, 25, tzinfo=UTC),
        ),
        _ev(
            EventType.CONTACT_REJECTED,
            {},
            ev_id=3,
            created_at=datetime(2026, 5, 26, tzinfo=UTC),
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.closed_at == date(2026, 5, 25)


def test_contact_rejected_skips_empty() -> None:
    events = [
        _ev(
            EventType.CONTACT_REJECTED,
            {},
            ev_id=1,
            created_at=datetime(2026, 5, 22, tzinfo=UTC),
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.EMPTY


def test_contact_rejected_preserves_full_text() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_appointment_date": "2026-06-01",
                "full_ru": "Перенос",
                "full_uz": "Kochirish",
            },
            ev_id=2,
        ),
        _ev(
            EventType.CONTACT_REJECTED,
            {},
            ev_id=3,
            created_at=datetime(2026, 5, 26, tzinfo=UTC),
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.full_ru == "Перенос"
    assert result.full_uz == "Kochirish"


def test_stale_submit_after_rejection_ignored() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.CONTACT_REJECTED,
            {},
            ev_id=2,
            created_at=datetime(2026, 5, 22, tzinfo=UTC),
        ),
        _ev(
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-05-25"},
            ev_id=3,
            created_at=datetime(2026, 5, 25, tzinfo=UTC),
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.closed_at == date(2026, 5, 22)


def test_ignores_non_analysis_events() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-24"},
            ev_id=1,
        ),
    ]
    assert compute_analyses(events, now=_NOW).kind == TrackBStageKind.EMPTY


def test_submitted_sets_closed_event_id_to_submit_event() -> None:
    # Bug 5: the close event id is recorded so the idle-line tie-break can sort
    # by "last actually-closed" uniformly across all stages.
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01"},
            ev_id=100,
        ),
        _ev(
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 100, "submitted_at": "2026-05-02"},
            ev_id=200,
            created_at=datetime(2026, 5, 2, tzinfo=UTC),
        ),
    ]
    state = compute_analyses(events, now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.closed_event_id == 200


def test_no_show_cancel_sets_closed_event_id() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01"},
            ev_id=100,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {"reason_code": "no_show", "cancel_date": "2026-05-03"},
            ev_id=300,
            created_at=datetime(2026, 5, 3, tzinfo=UTC),
        ),
    ]
    state = compute_analyses(events, now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert state.closed_event_id == 300


def test_contact_rejected_sets_closed_event_id() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01"},
            ev_id=100,
        ),
        _ev(
            EventType.CONTACT_REJECTED,
            {},
            ev_id=400,
            created_at=datetime(2026, 5, 4, tzinfo=UTC),
        ),
    ]
    state = compute_analyses(events, now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.closed_event_id == 400


def test_doctor_reschedule_event_does_not_touch_analyses() -> None:
    # Cross-fold safety: a doctor-chain ACTION_EXTENDED carries
    # new_scheduled_date (NO new_appointment_date). The chain guard must
    # reject it BEFORE the payload is read — otherwise a KeyError would
    # brick the whole list page (per-contact boundary catches only
    # ValueError/KeyError at fold level, and ordering matters).
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-05-26"},
            ev_id=2,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {"previous_event_id": 2, "new_scheduled_date": "2026-06-01"},
            ev_id=3,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.appointment_date == date(2026, 5, 25)  # untouched
    assert result.extension_count == 0


# --- SENT_TO_LAB (1c §4.6, plan C17): fold parity with ACTION_SCHEDULED ---


def test_sent_to_lab_activates_like_action_scheduled() -> None:
    events = [
        _ev(
            EventType.SENT_TO_LAB,
            {
                "send_id": 7,
                "lab_id": 1,
                "program": "surrogate",
                "appointment_date": "2026-05-25",
                "is_retake": False,
                "passport_id": 3,
                "full_ru": "отправила в лабораторию",
                "full_uz": "",
            },
            ev_id=42,
        )
    ]
    result = compute_analyses(events, now=_NOW)
    via_scheduled = compute_analyses(
        [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "analysis", "appointment_date": "2026-05-25"},
                ev_id=42,
            )
        ],
        now=_NOW,
    )
    assert result.kind == via_scheduled.kind == TrackBStageKind.ACTIVE
    assert result.appointment_date == via_scheduled.appointment_date
    assert result.appointment_event_id == via_scheduled.appointment_event_id == 42
    assert result.is_retake is False
    assert result.full_ru == "отправила в лабораторию"


def test_sent_to_lab_chains_action_extended() -> None:
    events = [
        _ev(
            EventType.SENT_TO_LAB,
            {"appointment_date": "2026-05-25", "is_retake": False},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_EXTENDED,
            {"previous_event_id": 1, "new_appointment_date": "2026-05-28"},
            ev_id=2,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.appointment_date == date(2026, 5, 28)
    assert result.extension_count == 1
    assert result.appointment_event_id == 2


def test_sent_to_lab_closed_by_submission() -> None:
    events = [
        _ev(
            EventType.SENT_TO_LAB,
            {"appointment_date": "2026-05-25", "is_retake": True},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-05-26"},
            ev_id=2,
        ),
    ]
    result = compute_analyses(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.is_retake is True
    assert result.submitted_at == date(2026, 5, 26)


def test_a_program_switch_becomes_the_visible_reason_on_a_live_stage() -> None:
    """fix-3 §4.12 (item l): the switch reason was written correctly and read by
    nobody — «Хочет быть донором — нужны деньги.» sat in the event while the
    card kept showing the dispatch sentence. It now overwrites the visible text
    of the LIVE stage (and only that: dates, kind and send anchoring stand)."""
    events = [
        _ev(
            EventType.SENT_TO_LAB,
            {
                "appointment_date": "2026-05-25",
                "send_id": 7,
                "full_ru": "сдаёт завтра",
                "full_uz": "ertaga topshiradi",
            },
            ev_id=10,
        ),
        _ev(
            EventType.PROGRAM_SWITCHED,
            {
                "program": "donor",
                "prev_program": "surrogate",
                "full_ru": "Хочет быть донором — нужны деньги.",
                "full_uz": "Donor bo'lishni xohlaydi — pul kerak.",
            },
            ev_id=11,
        ),
    ]

    state = compute_analyses(events, now=_NOW)

    assert state.full_ru == "Хочет быть донором — нужны деньги."
    assert state.full_uz == "Donor bo'lishni xohlaydi — pul kerak."
    assert state.reason_important is True  # a switch is always material
    assert state.kind is TrackBStageKind.ACTIVE
    assert state.appointment_date == date(2026, 5, 25)
    assert state.send_id == 7


def test_a_reasonless_program_switch_leaves_the_line_alone() -> None:
    # The first program SET carries no reason (only a change must) — it must not
    # blank the stage's own sentence.
    events = [
        _ev(
            EventType.SENT_TO_LAB,
            {
                "appointment_date": "2026-05-25",
                "send_id": 7,
                "full_ru": "сдаёт завтра",
                "full_uz": "ertaga topshiradi",
            },
            ev_id=10,
        ),
        _ev(
            EventType.PROGRAM_SWITCHED,
            {"program": "donor", "prev_program": None, "full_ru": "", "full_uz": ""},
            ev_id=11,
        ),
    ]

    assert compute_analyses(events, now=_NOW).full_ru == "сдаёт завтра"


def test_a_program_switch_without_a_live_stage_changes_nothing() -> None:
    events = [
        _ev(
            EventType.PROGRAM_SWITCHED,
            {"program": "donor", "full_ru": "передумала", "full_uz": "fikri"},
            ev_id=11,
        )
    ]

    state = compute_analyses(events, now=_NOW)

    assert state.kind is TrackBStageKind.EMPTY
    assert state.full_ru == ""
