"""History sub-card render — text, keyboard, truncation."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from typing import Any

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import CardAction
from potential.features.potential_pipeline.render.sub_history import (
    build_history_keyboard,
    build_history_text,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, EventType, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finale_preconditions import _NOT_MET


@pytest.fixture(autouse=True)
def _lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _ev(
    eid: int,
    etype: EventType,
    ts: datetime,
    by: int = 1,
    payload: dict[str, Any] | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=42,
        event_type=etype,
        payload=payload or {},
        created_at=ts,
        created_by=by,
    )


def _card_with(events: list[CandidateEvent]) -> PotentialCardData:
    contact = Contact.model_construct(id=42, name="Маша")
    return PotentialCardData(
        contact=contact,
        phones=[],
        events=events,
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
        finale_preconditions=_NOT_MET,
    )


# ---- text -----------------------------------------------------------------


def test_text_includes_session_separator() -> None:
    events = [
        _ev(
            1,
            EventType.ADDED_TO_PIPELINE,
            datetime(2026, 1, 1),
            by=10,
            payload={"disposition": "wants_program"},
        ),
        _ev(
            2,
            EventType.ACTION_SCHEDULED,
            datetime(2026, 1, 5),
            by=10,
            payload={"kind": "period_waiting", "expected_date": "2026-01-25"},
        ),
    ]
    card = _card_with(events)
    text = build_history_text(
        card,
        current_telegram_id=10,
        trainee_names={10: "Аня"},
    )
    assert "Работа trainee Аня" in text
    assert "ты" in text  # current trainee marker
    assert "ждём месячные до 25.01.2026" in text


def test_text_two_trainee_sessions_with_marker_on_current() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 1, 1), by=10),
        _ev(2, EventType.CONTACT_RETURNED_TO_QUEUE, datetime(2026, 2, 1), by=10),
        _ev(3, EventType.ADDED_TO_PIPELINE, datetime(2026, 3, 1), by=20),
    ]
    card = _card_with(events)
    text = build_history_text(
        card,
        current_telegram_id=20,
        trainee_names={10: "Аня", 20: "Марина"},
    )
    assert "trainee Аня" in text
    assert "trainee Марина" in text
    # `← ты` should appear exactly once.
    assert text.count("← ты") == 1


def test_open_session_uses_now_label() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 4, 1), by=10),
    ]
    card = _card_with(events)
    text = build_history_text(
        card,
        current_telegram_id=10,
        trainee_names={10: "Аня"},
    )
    assert "сейчас" in text


def test_text_falls_back_to_tid_when_pseudonym_missing() -> None:
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, datetime(2026, 4, 1), by=99),
    ]
    card = _card_with(events)
    text = build_history_text(
        card,
        current_telegram_id=99,
        trainee_names={99: "#99"},
    )
    assert "#99" in text


# ---- truncation (PM-S7-4) -------------------------------------------------


def test_text_truncates_when_over_budget() -> None:
    """100 sessions with synthetic events should overflow 3500 chars and trigger
    the truncation hint pointing to the older sessions removed first."""
    events: list[CandidateEvent] = []
    eid = 1
    for s in range(100):
        events.append(
            _ev(
                eid, EventType.ADDED_TO_PIPELINE, datetime(2026, 1, (s % 27) + 1), by=10
            ),
        )
        eid += 1
        events.append(
            _ev(
                eid,
                EventType.CONTACT_RETURNED_TO_QUEUE,
                datetime(2026, 2, (s % 27) + 1),
                by=10,
                payload={
                    "reason_ru": "тест",
                    "reason_uz": "test",
                    "available_from": "2026-05-21",
                },
            ),
        )
        eid += 1
    card = _card_with(events)
    text = build_history_text(
        card,
        current_telegram_id=10,
        trainee_names={10: "Аня"},
    )
    # Truncated.
    assert "более старых событий скрыто" in text
    assert len(text) <= 3700  # budget + headers + hint room


# ---- keyboard -------------------------------------------------------------


def test_build_history_keyboard_has_one_back_button() -> None:
    kb = build_history_keyboard(contact_id=42)
    assert len(kb.inline_keyboard) == 1
    assert len(kb.inline_keyboard[0]) == 1
    btn = kb.inline_keyboard[0][0]
    assert "Назад" in btn.text
    assert btn.callback_data is not None
    assert btn.callback_data.startswith("c:")
    assert CardAction.HISTORY_BACK.value in btn.callback_data
