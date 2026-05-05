"""MainCardTemplates bilingual + button labels."""

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)


@pytest.fixture(autouse=True)
def _lang():
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def test_track_empty_a_bilingual() -> None:
    _lang_var.set("ru")
    assert MainCardTemplates.track_a_empty() == "⏳ Цикл/Коки — не назначено"
    _lang_var.set("uz")
    assert (
        "Sikl/Koki" in MainCardTemplates.track_a_empty()
        or "Oylik" in MainCardTemplates.track_a_empty()
    )


def test_track_empty_b_bilingual() -> None:
    _lang_var.set("ru")
    assert MainCardTemplates.track_b_empty() == "🧪 Анализы — не назначено"
    _lang_var.set("uz")
    assert "Tahlil" in MainCardTemplates.track_b_empty()


def test_all_eight_button_labels_return_strings() -> None:
    # S14 Phase 6: btn_history dropped — per-card История feature deleted.
    for fn in [
        MainCardTemplates.btn_period,
        MainCardTemplates.btn_analyses,
        MainCardTemplates.btn_other,
        MainCardTemplates.btn_final,
        MainCardTemplates.btn_edit,
        MainCardTemplates.btn_return_to_queue,
        MainCardTemplates.btn_archive,
        MainCardTemplates.btn_back_to_list,
    ]:
        assert isinstance(fn(), str) and len(fn()) > 0


def test_back_to_list_button_bilingual() -> None:
    _lang_var.set("ru")
    assert "К списку" in MainCardTemplates.btn_back_to_list()
    _lang_var.set("uz")
    assert "Ro'yxat" in MainCardTemplates.btn_back_to_list()


def test_popup_contact_not_found_bilingual() -> None:
    _lang_var.set("ru")
    assert "не найдена" in MainCardTemplates.popup_contact_not_found()
    _lang_var.set("uz")
    assert "topilmadi" in MainCardTemplates.popup_contact_not_found()


# S14 Phase 5: `test_mode_banners_present` deleted — all four mode-banner
# templates (mode_other_active_banner / mode_rejected_banner /
# mode_in_program_banner / mode_not_joined_banner) are gone. The card
# always renders the standard A→B→C track-lines body via
# `_build_mode_body`. See `test_main_card_render.py` for body assertions.
