"""F2-33: the manager's words are ALWAYS stored; only IMPORTANCE decides display.

Before fix-5 one field did both jobs: an empty `full_ru` meant «not recorded AND
not shown», so a reason judged unworth showing was simply never written — and the
archive lost the manager's formulation for good. Now the text is always
persisted and a separate `important` payload flag drives the accordion.

Legacy payloads (no `important` key) fall back to `bool(full_ru)`, which is what
the old `extension_count > 0` gate amounted to in practice — a first scheduling
carries no typed reason, a reschedule does.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (
    build_analyses_lines,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.compute_analyses import compute_analyses

_TODAY = date(2026, 7, 27)


def _ev(
    ev_id: int, event_type: EventType, payload: dict[str, object]
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=1,
        event_type=event_type,
        payload=payload,
        created_at=datetime(2026, 7, 20, tzinfo=UTC),
        created_by=None,
    )


def _scheduled_then_rescheduled(
    reschedule_payload: dict[str, object],
) -> list[CandidateEvent]:
    return [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-07-25"},
        ),
        _ev(
            2,
            EventType.ACTION_EXTENDED,
            {"previous_event_id": 1, "new_appointment_date": "2026-07-30"}
            | reschedule_payload,
        ),
    ]


def test_an_unimportant_reason_is_still_stored_on_the_state() -> None:
    """The archive keeps the words even when the card will not show them."""
    state = compute_analyses(
        _scheduled_then_rescheduled(
            {"full_ru": "перенос на пятницу", "important": False}
        ),
        now=_TODAY,
    )
    assert state.full_ru == "перенос на пятницу"
    assert state.reason_important is False


def test_an_unimportant_reason_renders_no_accordion() -> None:
    state = compute_analyses(
        _scheduled_then_rescheduled(
            {"full_ru": "перенос на пятницу", "important": False}
        ),
        now=_TODAY,
    )
    line = build_analyses_lines(state, _TODAY)[0]
    assert line.full_ru == ""


def test_an_important_reason_does_render() -> None:
    state = compute_analyses(
        _scheduled_then_rescheduled({"full_ru": "легла в больницу", "important": True}),
        now=_TODAY,
    )
    assert state.reason_important is True
    line = build_analyses_lines(state, _TODAY)[0]
    assert line.full_ru == "легла в больницу"


def test_a_legacy_payload_with_words_still_renders() -> None:
    """No `important` key (every event written before fix-5) → `bool(full_ru)`,
    so the cards of already-stored girls look exactly as they did."""
    state = compute_analyses(
        _scheduled_then_rescheduled({"full_ru": "легла в больницу"}), now=_TODAY
    )
    assert state.reason_important is True
    assert build_analyses_lines(state, _TODAY)[0].full_ru == "легла в больницу"


def test_a_legacy_payload_without_words_renders_nothing() -> None:
    state = compute_analyses(_scheduled_then_rescheduled({}), now=_TODAY)
    assert state.reason_important is False
    assert build_analyses_lines(state, _TODAY)[0].full_ru == ""
