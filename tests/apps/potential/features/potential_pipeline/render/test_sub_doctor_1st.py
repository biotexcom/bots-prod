"""S40 Bug 9 — sub_doctor_1st render module tests."""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

from apps.potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from apps.potential.features.potential_pipeline.render.sub_doctor_1st import (
    build_sub_doctor_1st_keyboard,
    build_sub_doctor_1st_text,
)
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.enums import TrackBStageKind
from libs.core.i18n import _lang_var


class TestBuildSubDoctor1stKeyboard:
    def test_has_5_buttons(self) -> None:
        kb = build_sub_doctor_1st_keyboard(contact_id=1)
        buttons = [b for row in kb.inline_keyboard for b in row]
        assert len(buttons) == 5

    def test_button_labels_and_order(self) -> None:
        # Owner-fixed layout: verdicts / reschedule+reject / back alone.
        kb = build_sub_doctor_1st_keyboard(contact_id=1)
        labels = [b.text for row in kb.inline_keyboard for b in row]
        assert labels == [
            "🟢 Подходит",
            "🤒 Лечение",
            "📅 Перенести",
            "🔴 Не подходит",
            "◀ Назад",
        ]

    def test_layout_2_2_1(self) -> None:
        kb = build_sub_doctor_1st_keyboard(contact_id=1)
        assert [len(row) for row in kb.inline_keyboard] == [2, 2, 1]

    def test_reschedule_callback(self) -> None:
        kb = build_sub_doctor_1st_keyboard(contact_id=5)
        cbs = [b.callback_data for row in kb.inline_keyboard for b in row]
        assert (
            cbs[2]
            == TrackBSub(action=TrackBSubAction.DOCTOR1_RESCHEDULE, contact_id=5).pack()
        )

    def test_uz_labels_differ(self) -> None:
        _lang_var.set("ru")
        ru_labels = [
            b.text
            for row in build_sub_doctor_1st_keyboard(contact_id=1).inline_keyboard
            for b in row
        ]
        _lang_var.set("uz")
        try:
            uz_labels = [
                b.text
                for row in build_sub_doctor_1st_keyboard(
                    contact_id=1,
                ).inline_keyboard
                for b in row
            ]
            assert ru_labels != uz_labels
        finally:
            _lang_var.set("ru")


def _mock_card(
    *,
    scheduled_date: date | None = date(2026, 6, 1),
) -> MagicMock:
    card = MagicMock()
    card.contact.name = "Тест"
    card.contact.age = 25
    card.contact.date_of_birth = None  # mig 018: display_age falls back to age
    card.contact.city = None
    card.contact.program_type = None
    card.doctor_1st = Doctor1stState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=scheduled_date,
    )
    card.events = []
    return card


class TestBuildSubDoctor1stText:
    def test_includes_header_and_date(self) -> None:
        text = build_sub_doctor_1st_text(
            card=_mock_card(),
            now=date(2026, 5, 20),
        )
        assert "🥼" in text
        assert "Тест" in text

    def test_overdue_has_warning(self) -> None:
        text = build_sub_doctor_1st_text(
            card=_mock_card(scheduled_date=date(2026, 5, 10)),
            now=date(2026, 5, 20),
        )
        assert "⚠️" in text

    def test_none_date_fallback(self) -> None:
        text = build_sub_doctor_1st_text(
            card=_mock_card(scheduled_date=None),
            now=date(2026, 5, 20),
        )
        assert "🥼" in text
