"""Phase S39 — program choice keyboard: ❓ Другое + styled buttons."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.callbacks import ProgramChoiceAction
from apps.potential.features.potential_pipeline.handlers.track_b.program_choice import (
    _build_keyboard,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ProgramChoiceTemplates,
)
from libs.core.i18n import _lang_var


def test_other_action_exists() -> None:
    assert hasattr(ProgramChoiceAction, "OTHER")
    assert ProgramChoiceAction.OTHER.value == "other"


def test_btn_other_ru() -> None:
    assert "❓" in ProgramChoiceTemplates.btn_other()


def test_btn_other_uz() -> None:
    _lang_var.set("uz")
    try:
        text = ProgramChoiceTemplates.btn_other()
        assert "❓" in text
        assert "Boshqa" in text
    finally:
        _lang_var.set("ru")


def test_keyboard_null_program_no_other() -> None:
    kb = _build_keyboard(program_type=None)
    all_texts = [b.text for row in kb.inline_keyboard for b in row]
    assert not any("❓" in t for t in all_texts)
    # B2: one button per row — surrogate+donor / surrogate / donor / back.
    assert len(kb.inline_keyboard) == 4
    assert all(len(row) == 1 for row in kb.inline_keyboard)


def test_keyboard_surrogate_has_other() -> None:
    kb = _build_keyboard(program_type="surrogate")
    all_texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("❓" in t for t in all_texts)


def test_keyboard_buttons_are_styled() -> None:
    kb = _build_keyboard(program_type="surrogate")
    for row in kb.inline_keyboard:
        for btn in row:
            assert btn.style == "primary"
