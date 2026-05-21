"""S40 Bug 9 — sub_doctor_1st render module tests."""

from __future__ import annotations

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.sub_doctor_1st import (
    build_sub_doctor_1st_keyboard,
)


class TestBuildSubDoctor1stKeyboard:
    def test_has_4_buttons(self) -> None:
        kb = build_sub_doctor_1st_keyboard(contact_id=1)
        buttons = [b for row in kb.inline_keyboard for b in row]
        assert len(buttons) == 4

    def test_button_labels_correct(self) -> None:
        kb = build_sub_doctor_1st_keyboard(contact_id=1)
        labels = [b.text for row in kb.inline_keyboard for b in row]
        assert "🟢 Подходит" in labels
        assert "🤒 Лечение" in labels
        assert "◀ Назад" in labels
        assert "🔴 Не подходит" in labels

    def test_2x2_layout(self) -> None:
        kb = build_sub_doctor_1st_keyboard(contact_id=1)
        assert len(kb.inline_keyboard) == 2
        assert len(kb.inline_keyboard[0]) == 2
        assert len(kb.inline_keyboard[1]) == 2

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
