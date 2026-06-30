"""build_history_suggestion -- pure function over candidate event history."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.history_suggestion import build_history_suggestion
from libs.core.i18n import _lang_var


def _ev(
    et: EventType,
    *,
    ts: datetime,
    payload: dict[str, Any] | None = None,
    eid: int = 1,
) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=42,
        event_type=et,
        payload=payload or {},
        created_at=ts,
        created_by=None,
    )


# ---- empty / no-match ----


def test_empty_history_returns_none() -> None:
    assert build_history_suggestion([]) is None


def test_only_added_to_pipeline_returns_none() -> None:
    events = [
        _ev(
            EventType.ADDED_TO_PIPELINE,
            ts=datetime(2026, 1, 1),
            payload={"disposition": "wants_program"},
        ),
    ]
    assert build_history_suggestion(events) is None


def test_only_doctor_reject_returns_none() -> None:
    """`doctor_reject` is excluded — archive-only path."""
    events = [
        _ev(
            EventType.CONTACT_REJECTED,
            ts=datetime(2026, 4, 1),
            payload={
                "reason_code": "doctor_reject",
                "reason_ru": "плохие анализы",
                "reason_uz": "yomon tahlil",
            },
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            ts=datetime(2026, 3, 1),
            payload={
                "reason_code": "doctor_reject",  # also excluded under any event_type
                "reason_ru": "x",
                "reason_uz": "y",
            },
        ),
    ]
    assert build_history_suggestion(events) is None


# ---- single-match ----


@pytest.mark.parametrize(
    ("reason_code", "expected_ru", "expected_uz"),
    [
        ("no_show", "не пришла", "kelmadi"),
        ("not_treated", "не лечилась", "davolanmagan"),
        ("stopped_coke", "побочки", "yon ta'sirlar"),
        ("period_cancelled", "ошибка цикла", "tsikl xatosi"),
        ("other_cancelled", "передумала", "fikrini o'zgartirdi"),
    ],
)
def test_eligible_action_cancelled_codes(
    reason_code: str,
    expected_ru: str,
    expected_uz: str,
) -> None:
    events = [
        _ev(
            EventType.ACTION_CANCELLED,
            ts=datetime(2026, 4, 1),
            payload={
                "reason_code": reason_code,
                "reason_ru": expected_ru,
                "reason_uz": expected_uz,
            },
        ),
    ]
    suggestion = build_history_suggestion(events)
    assert suggestion is not None
    assert suggestion.code == "history_last"
    assert suggestion.reason_ru == expected_ru
    assert suggestion.reason_uz == expected_uz


def test_not_joined_eligible() -> None:
    """`contact_not_joined_program` carries the `not_joined` reason_code."""
    events = [
        _ev(
            EventType.CONTACT_NOT_JOINED_PROGRAM,
            ts=datetime(2026, 4, 1),
            payload={
                "reason_code": "not_joined",
                "reason_ru": "муж запретил",
                "reason_uz": "eri ruxsat bermadi",
            },
        ),
    ]
    suggestion = build_history_suggestion(events)
    assert suggestion is not None
    assert suggestion.reason_ru == "муж запретил"
    assert suggestion.reason_uz == "eri ruxsat bermadi"


# ---- newest-wins ----


def test_picks_newest_match_when_multiple() -> None:
    """Repository returns events ordered ASC by (created_at, id) — last match wins."""
    events = [
        _ev(
            EventType.ACTION_CANCELLED,
            ts=datetime(2026, 1, 1),
            eid=1,
            payload={
                "reason_code": "stopped_coke",
                "reason_ru": "первая",
                "reason_uz": "birinchi",
            },
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            ts=datetime(2026, 4, 1),
            eid=2,
            payload={
                "reason_code": "no_show",
                "reason_ru": "вторая",
                "reason_uz": "ikkinchi",
            },
        ),
    ]
    suggestion = build_history_suggestion(events)
    assert suggestion is not None
    assert suggestion.reason_ru == "вторая"


def test_skips_doctor_reject_to_find_older_eligible() -> None:
    """A newer doctor_reject must NOT mask an older eligible event."""
    events = [
        _ev(
            EventType.ACTION_CANCELLED,
            ts=datetime(2026, 1, 1),
            eid=1,
            payload={
                "reason_code": "stopped_coke",
                "reason_ru": "побочки",
                "reason_uz": "yon ta'sirlar",
            },
        ),
        _ev(
            EventType.CONTACT_REJECTED,
            ts=datetime(2026, 4, 1),
            eid=2,
            payload={
                "reason_code": "doctor_reject",
                "reason_ru": "врач отказал",
                "reason_uz": "shifokor rad etdi",
            },
        ),
    ]
    suggestion = build_history_suggestion(events)
    assert suggestion is not None
    assert suggestion.reason_ru == "побочки"


# ---- legacy fallback (`reason` + `lang`) ----


def test_legacy_reason_field_fallback_for_both_languages() -> None:
    """Pre-S4 events stored a single `reason` string under one lang only."""
    events = [
        _ev(
            EventType.ACTION_CANCELLED,
            ts=datetime(2025, 12, 1),
            payload={
                "reason_code": "no_show",
                "reason": "не отвечает",
                "lang": "ru",
            },
        ),
    ]
    suggestion = build_history_suggestion(events)
    assert suggestion is not None
    assert suggestion.reason_ru == "не отвечает"
    assert suggestion.reason_uz == "не отвечает"


def test_label_uses_uz_branch_when_lang_var_uz() -> None:
    events = [
        _ev(
            EventType.ACTION_CANCELLED,
            ts=datetime(2026, 4, 1),
            payload={
                "reason_code": "no_show",
                "reason_ru": "не пришла",
                "reason_uz": "kelmadi",
            },
        ),
    ]
    token = _lang_var.set("uz")
    try:
        suggestion = build_history_suggestion(events)
    finally:
        _lang_var.reset(token)
    assert suggestion is not None
    assert suggestion.label == "kelmadi"


def test_label_uses_ru_branch_by_default() -> None:
    events = [
        _ev(
            EventType.ACTION_CANCELLED,
            ts=datetime(2026, 4, 1),
            payload={
                "reason_code": "no_show",
                "reason_ru": "не пришла",
                "reason_uz": "kelmadi",
            },
        ),
    ]
    suggestion = build_history_suggestion(events)
    assert suggestion is not None
    assert suggestion.label == "не пришла"


# ---- payload edge cases ----


def test_missing_reason_code_skipped() -> None:
    events = [
        _ev(
            EventType.ACTION_CANCELLED,
            ts=datetime(2026, 4, 1),
            payload={"reason_ru": "x", "reason_uz": "y"},
        ),
    ]
    assert build_history_suggestion(events) is None


def test_non_string_reason_code_skipped() -> None:
    events = [
        _ev(
            EventType.ACTION_CANCELLED,
            ts=datetime(2026, 4, 1),
            payload={"reason_code": 42, "reason_ru": "x", "reason_uz": "y"},
        ),
    ]
    assert build_history_suggestion(events) is None


def test_unknown_reason_code_skipped() -> None:
    events = [
        _ev(
            EventType.ACTION_CANCELLED,
            ts=datetime(2026, 4, 1),
            payload={
                "reason_code": "made_up_code",
                "reason_ru": "x",
                "reason_uz": "y",
            },
        ),
    ]
    assert build_history_suggestion(events) is None


# ---- property: every doctor_reject-only history returns None ----


@given(
    rejects=st.lists(
        st.fixed_dictionaries(
            {
                "reason_ru": st.text(min_size=1, max_size=20),
                "reason_uz": st.text(min_size=1, max_size=20),
            },
        ),
        min_size=1,
        max_size=5,
    ),
)
def test_property_doctor_reject_only_history_is_none(
    rejects: list[dict[str, str]],
) -> None:
    events = [
        _ev(
            EventType.CONTACT_REJECTED,
            ts=datetime(2026, 4, idx + 1),
            eid=idx,
            payload={
                "reason_code": "doctor_reject",
                "reason_ru": r["reason_ru"],
                "reason_uz": r["reason_uz"],
            },
        )
        for idx, r in enumerate(rejects, start=1)
    ]
    assert build_history_suggestion(events) is None
