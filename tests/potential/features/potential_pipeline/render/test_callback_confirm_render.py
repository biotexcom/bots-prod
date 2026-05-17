"""Tests for the callback-flow confirmation card renderer (Phase S6 Phase 9).

Verifies:
  * `build_callback_confirm_text` reads the latest CONTACT_RETURNED_TO_QUEUE
    event and formats reason + returned_at + available_from (= +30d).
  * UZ-language fork picks `reason_uz`; RU picks `reason_ru`.
  * Legacy `reason` field falls through when `reason_ru`/`_uz` are missing.
  * Missing event renders empty placeholders (graceful degradation).
  * Keyboard has exactly one `[◀ К списку]` row carrying the existing
    `PotCard(BACK_TO_LIST)` callback.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.render.callback_confirm import (
    build_callback_confirm_keyboard,
    build_callback_confirm_text,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, EventType, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    CokeState,
    PeriodState,
    CokeState,
    PeriodState,
    PeriodTrackState,
)

_TG_ID = 7
_CID = 42


def _contact() -> Contact:
    return Contact.model_validate(
        {
            "id": _CID,
            "name": "Test",
            "age": 28,
            "created_at": datetime(2026, 1, 1),
            "updated_at": datetime(2026, 1, 1),
        }
    )


def _event(
    *,
    eid: int = 1,
    event_type: EventType = EventType.CONTACT_RETURNED_TO_QUEUE,
    payload: dict[str, Any] | None = None,
    created_at: datetime | None = None,
) -> CandidateEvent:
    return CandidateEvent.model_validate(
        {
            "id": eid,
            "contact_id": _CID,
            "event_type": event_type,
            "payload": payload or {},
            "created_at": created_at or datetime(2026, 4, 21, 12, 30, 0),
            "created_by": _TG_ID,
        }
    )


def _card(events: list[CandidateEvent]) -> PotentialCardData:
    return PotentialCardData(
        contact=_contact(),
        phones=[],
        events=events,
        period=PeriodState(), coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


# ---- text ----------------------------------------------------------


def test_build_text_picks_latest_returned_event() -> None:
    """Two return events present -> newest one wins (last in list)."""
    older = _event(
        eid=1,
        payload={"reason_ru": "старая", "reason_uz": "eski"},
        created_at=datetime(2026, 4, 1),
    )
    newer = _event(
        eid=2,
        payload={"reason_ru": "новая", "reason_uz": "yangi"},
        created_at=datetime(2026, 4, 21),
    )
    text = build_callback_confirm_text(_card([older, newer]))
    assert "новая" in text
    assert "старая" not in text
    # available_from = 2026-04-21 + 30d = 2026-05-21.
    assert "2026-05-21" in text
    assert "2026-04-21" in text


def test_build_text_uz_uses_reason_uz() -> None:
    _lang_var.set("uz")
    ev = _event(payload={"reason_ru": "побочки", "reason_uz": "yon tasirlar"})
    text = build_callback_confirm_text(_card([ev]))
    assert "yon tasirlar" in text
    assert "побочки" not in text


def test_build_text_legacy_reason_falls_through() -> None:
    """Pre-S4 events only have `reason` -- renderer falls back to it."""
    ev = _event(payload={"reason": "одиночное поле"})
    text = build_callback_confirm_text(_card([ev]))
    assert "одиночное поле" in text


def test_build_text_no_event_renders_empty_placeholders() -> None:
    """No CONTACT_RETURNED_TO_QUEUE event -> graceful empty placeholders."""
    text = build_callback_confirm_text(_card([]))
    # Header still renders (contact name); body is the template with empty
    # interpolations -- shouldn't crash.
    assert "Test" in text


def test_build_text_ignores_non_return_events() -> None:
    """Other event types in the list are skipped during the latest-event scan."""
    other = _event(
        eid=1,
        event_type=EventType.ACTION_CANCELLED,
        payload={"reason_ru": "должна быть проигнорирована"},
        created_at=datetime(2026, 4, 22),
    )
    ret = _event(
        eid=2,
        payload={"reason_ru": "правильная"},
        created_at=datetime(2026, 4, 20),
    )
    text = build_callback_confirm_text(_card([other, ret]))
    assert "правильная" in text
    assert "должна быть проигнорирована" not in text


# ---- keyboard ------------------------------------------------------


def test_build_keyboard_has_single_back_to_list_button() -> None:
    kb = build_callback_confirm_keyboard(contact_id=_CID)
    assert len(kb.inline_keyboard) == 1
    row = kb.inline_keyboard[0]
    assert len(row) == 1
    btn = row[0]
    assert "К списку" in btn.text or "Ro'yxatga" in btn.text
    expected = PotCard(action=CardAction.BACK_TO_LIST).pack()
    assert btn.callback_data == expected
