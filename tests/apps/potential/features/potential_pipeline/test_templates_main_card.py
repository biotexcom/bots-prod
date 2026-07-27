"""MainCardTemplates bilingual + button labels."""

from collections.abc import Generator

import pytest

from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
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


def test_btn_coke_bilingual() -> None:
    token = _lang_var.set("ru")
    assert MainCardTemplates.btn_coke() == "💊 Коки"
    _lang_var.reset(token)
    token = _lang_var.set("uz")
    assert MainCardTemplates.btn_coke() == "💊 Koklar"
    _lang_var.reset(token)


def test_btn_donor_2nd_bilingual() -> None:
    token = _lang_var.set("ru")
    assert MainCardTemplates.btn_donor_2nd() == "🥼🥼 2-й врач"
    _lang_var.reset(token)
    token = _lang_var.set("uz")
    assert MainCardTemplates.btn_donor_2nd() == "🥼🥼 2-shifokor"
    _lang_var.reset(token)


def test_line_anketa_age_unconfirmed_bilingual() -> None:
    _lang_var.set("ru")
    assert "паспортом" in MainCardTemplates.line_anketa_age_unconfirmed(43)
    _lang_var.set("uz")
    assert "pasport" in MainCardTemplates.line_anketa_age_unconfirmed(43)


def test_popup_door_age_surrogate_texts() -> None:
    """fix-5 (owner ruling 2026-07-27): the age door wears the AUTHORED wording;
    it supersedes `popup_age_stop(age)`, which is retired with its last caller."""
    _lang_var.set("ru")
    assert (
        MainCardTemplates.popup_door_age_surrogate()
        == "⚠️ Девушка старше 40, не может быть сурмамой"
    )
    _lang_var.set("uz")
    try:
        assert (
            MainCardTemplates.popup_door_age_surrogate()
            == "⚠️ Qiz 40 yoshdan katta, surmama bo'la olmaydi"
        )
    finally:
        _lang_var.set("ru")


def test_popup_dif_blocked_bilingual() -> None:
    # ф6 §4.16-D: surrogate_donor ДИФ wording replaced (owner verbatim).
    _lang_var.set("ru")
    assert MainCardTemplates.popup_dif_blocked_donor() == "⚠️ Донорам ДИФ не колется"
    assert "клинике" in MainCardTemplates.popup_dif_blocked_surrogate_donor()
    _lang_var.set("uz")
    assert MainCardTemplates.popup_dif_blocked_donor() == "⚠️ Donorlarga DIF qilinmaydi"
    assert "klinikada" in MainCardTemplates.popup_dif_blocked_surrogate_donor()
