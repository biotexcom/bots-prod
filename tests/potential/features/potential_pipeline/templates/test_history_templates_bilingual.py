"""S7: bilingual history templates — UZ ≠ RU snapshots per event type.

PM-S7-13 guard: every EventType member has a non-warning rendering.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from typing import Any

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.history import (
    HistoryTemplates,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType


@pytest.fixture(autouse=True)
def _lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _ev(et: EventType, payload: dict[str, Any] | None = None) -> CandidateEvent:
    return CandidateEvent(
        id=1,
        contact_id=42,
        event_type=et,
        payload=payload or {},
        created_at=datetime(2026, 4, 26),
        created_by=10,
    )


def test_title_differs() -> None:
    _lang_var.set("ru")
    ru = HistoryTemplates.title()
    _lang_var.set("uz")
    uz = HistoryTemplates.title()
    assert ru != uz


def test_btn_back_differs() -> None:
    _lang_var.set("ru")
    ru = HistoryTemplates.btn_back()
    _lang_var.set("uz")
    uz = HistoryTemplates.btn_back()
    assert ru != uz


def test_session_separator_differs_with_you_marker() -> None:
    _lang_var.set("ru")
    ru = HistoryTemplates.session_separator(
        name="Аня",
        start="10.04.2026",
        end="12.08.2026",
        you=True,
    )
    _lang_var.set("uz")
    uz = HistoryTemplates.session_separator(
        name="Anya",
        start="10.04.2026",
        end="12.08.2026",
        you=True,
    )
    assert ru != uz
    assert "ты" in ru
    assert "sen" in uz


def test_session_separator_no_you_marker() -> None:
    _lang_var.set("ru")
    s = HistoryTemplates.session_separator(
        name="Аня",
        start="10.04",
        end="12.08.2026",
        you=False,
    )
    assert "ты" not in s
    assert "Работа" in s


def test_truncated_older_hint_differs() -> None:
    _lang_var.set("ru")
    ru = HistoryTemplates.truncated_older_hint(hidden=5)
    _lang_var.set("uz")
    uz = HistoryTemplates.truncated_older_hint(hidden=5)
    assert ru != uz


def test_added_to_pipeline_differs() -> None:
    ev = _ev(EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"})
    _lang_var.set("ru")
    ru = HistoryTemplates.format(event=ev, lang="ru")
    _lang_var.set("uz")
    uz = HistoryTemplates.format(event=ev, lang="uz")
    assert ru != uz
    assert "wants_program" in ru


def test_action_scheduled_period_waiting_ru() -> None:
    ev = _ev(
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-01-25"},
    )
    s = HistoryTemplates.format(event=ev, lang="ru")
    assert "ждём месячные" in s
    assert "25.01.2026" in s


def test_action_scheduled_treatment_with_description() -> None:
    ev = _ev(
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "end_date": "2026-05-15",
            "description_ru": "антибиотики",
            "description_uz": "antibiotik",
        },
    )
    _lang_var.set("ru")
    ru = HistoryTemplates.format(event=ev, lang="ru")
    _lang_var.set("uz")
    uz = HistoryTemplates.format(event=ev, lang="uz")
    assert "антибиотики" in ru
    assert "antibiotik" in uz


def test_action_completed_period_started() -> None:
    ev = _ev(EventType.ACTION_COMPLETED, {"reason_code": "period_started"})
    ru = HistoryTemplates.format(event=ev, lang="ru")
    assert "месячные пришли" in ru


def test_action_cancelled_with_reason() -> None:
    ev = _ev(
        EventType.ACTION_CANCELLED,
        {
            "reason_code": "no_show",
            "reason_ru": "не отвечает",
            "reason_uz": "javob bermayapti",
        },
    )
    _lang_var.set("ru")
    ru = HistoryTemplates.format(event=ev, lang="ru")
    _lang_var.set("uz")
    uz = HistoryTemplates.format(event=ev, lang="uz")
    assert "не отвечает" in ru
    assert "javob bermayapti" in uz


def test_analysis_submitted() -> None:
    ev = _ev(EventType.ANALYSIS_SUBMITTED, {"submitted_at": "2026-04-18"})
    s = HistoryTemplates.format(event=ev, lang="ru")
    assert "сдала анализы 18.04.2026" in s


def test_analysis_result_treatment_with_note() -> None:
    ev = _ev(
        EventType.ANALYSIS_RESULT,
        {
            "verdict": "treatment_needed",
            "doctor_note_ru": "гонорея",
            "doctor_note_uz": "gonoreya",
        },
    )
    ru = HistoryTemplates.format(event=ev, lang="ru")
    assert "лечение" in ru
    assert "гонорея" in ru


def test_contact_rejected() -> None:
    ev = _ev(
        EventType.CONTACT_REJECTED,
        {"reason_ru": "бесплодие", "reason_uz": "bepushtlik"},
    )
    _lang_var.set("ru")
    ru = HistoryTemplates.format(event=ev, lang="ru")
    _lang_var.set("uz")
    uz = HistoryTemplates.format(event=ev, lang="uz")
    assert "не подходит" in ru
    assert "mos kelmaydi" in uz


def test_contact_archived() -> None:
    ev = _ev(
        EventType.CONTACT_ARCHIVED,
        {"reason_ru": "тест", "reason_uz": "test"},
    )
    ru = HistoryTemplates.format(event=ev, lang="ru")
    assert "архив" in ru


def test_contact_returned_to_queue() -> None:
    ev = _ev(
        EventType.CONTACT_RETURNED_TO_QUEUE,
        {
            "reason_ru": "побочки",
            "reason_uz": "yon ta'sirlar",
            "available_from": "2026-05-21",
        },
    )
    ru = HistoryTemplates.format(event=ev, lang="ru")
    assert "вернули в обзвон" in ru
    assert "21.05.2026" in ru


def test_contact_joined_program() -> None:
    ev = _ev(EventType.CONTACT_JOINED_PROGRAM, {"reason_code": "joined"})
    _lang_var.set("ru")
    ru = HistoryTemplates.format(event=ev, lang="ru")
    _lang_var.set("uz")
    uz = HistoryTemplates.format(event=ev, lang="uz")
    assert "программу" in ru
    assert "dasturga" in uz


def test_contact_not_joined_program() -> None:
    ev = _ev(
        EventType.CONTACT_NOT_JOINED_PROGRAM,
        {"reason_ru": "муж против", "reason_uz": "eri qarshi"},
    )
    ru = HistoryTemplates.format(event=ev, lang="ru")
    assert "не попала в программу" in ru


def test_pm_s7_13_no_unknown_event_warnings_for_real_event_types() -> None:
    """PM-S7-13 guard: every EventType member must have a non-warning rendering.

    A new EventType added without updating _format_body would render as
    '⚠️ неизвестное событие: <value>' — this test ensures every defined
    member has a real bilingual line.
    """
    payloads_by_type = {
        EventType.ADDED_TO_PIPELINE: {"disposition": "thinking"},
        EventType.ACTION_SCHEDULED: {
            "kind": "period_waiting",
            "expected_date": "2026-04-25",
        },
        EventType.ACTION_EXTENDED: {"new_expected_date": "2026-04-30"},
        EventType.ACTION_COMPLETED: {"reason_code": "period_started"},
        EventType.ACTION_CANCELLED: {
            "reason_code": "no_show",
            "reason_ru": "x",
            "reason_uz": "y",
        },
        EventType.ANALYSIS_SUBMITTED: {"submitted_at": "2026-04-18"},
        EventType.ANALYSIS_RESULT: {"verdict": "ok"},
        EventType.CONTACT_REJECTED: {"reason_ru": "x", "reason_uz": "y"},
        EventType.CONTACT_ARCHIVED: {"reason_ru": "x", "reason_uz": "y"},
        EventType.CONTACT_RETURNED_TO_QUEUE: {"reason_ru": "x", "reason_uz": "y"},
        EventType.CONTACT_JOINED_PROGRAM: {"reason_code": "joined"},
        EventType.CONTACT_NOT_JOINED_PROGRAM: {"reason_ru": "x", "reason_uz": "y"},
    }
    for et in EventType:
        ev = _ev(et, payloads_by_type[et])
        _lang_var.set("ru")
        s_ru = HistoryTemplates.format(event=ev, lang="ru")
        _lang_var.set("uz")
        s_uz = HistoryTemplates.format(event=ev, lang="uz")
        assert "⚠️ неизвестное событие" not in s_ru, et
        assert "noma'lum voqea" not in s_uz, et
