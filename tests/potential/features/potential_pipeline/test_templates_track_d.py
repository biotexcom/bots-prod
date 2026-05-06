"""Phase S16b — bilingual templates for Track D (DIF + Flight)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var


@pytest.fixture
def ru_lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(token)


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_dif_rescheduled_ru(ru_lang: None) -> None:
    _ = ru_lang
    from potential.features.potential_pipeline.templates.track_d import (
        TrackDMainLineTemplates,
    )

    line = TrackDMainLineTemplates.dif_rescheduled(day_month="15 мая")
    assert "💉" in line
    assert "<b>ДИФ</b>" in line
    assert "15 мая" in line


def test_dif_rescheduled_uz(uz_lang: None) -> None:
    _ = uz_lang
    from potential.features.potential_pipeline.templates.track_d import (
        TrackDMainLineTemplates,
    )

    line = TrackDMainLineTemplates.dif_rescheduled(day_month="15 may")
    assert "💉" in line
    assert "<b>DIF</b>" in line
    assert "15 may" in line


def test_dif_rescheduled_with_short_ru(ru_lang: None) -> None:
    _ = ru_lang
    from potential.features.potential_pipeline.templates.track_d import (
        TrackDMainLineTemplates,
    )

    line = TrackDMainLineTemplates.dif_rescheduled_with_short(
        day_month="15 мая",
        short="ждём анализы",
    )
    assert "💉" in line
    assert "«ждём анализы»" in line


def test_dif_injected_ru(ru_lang: None) -> None:
    _ = ru_lang
    from potential.features.potential_pipeline.templates.track_d import (
        TrackDMainLineTemplates,
    )

    line = TrackDMainLineTemplates.dif_injected(day_month="5 мая")
    assert "✅" in line
    assert "<b>ДИФ</b>" in line
    assert "5 мая" in line


def test_dif_skipped_ru(ru_lang: None) -> None:
    _ = ru_lang
    from potential.features.potential_pipeline.templates.track_d import (
        TrackDMainLineTemplates,
    )

    line = TrackDMainLineTemplates.dif_skipped(
        day_month="5 мая",
        short="передумала",
    )
    assert "❌" in line
    assert "<b>ДИФ</b>" in line
    assert "«передумала»" in line


def test_flight_rescheduled_ru(ru_lang: None) -> None:
    _ = ru_lang
    from potential.features.potential_pipeline.templates.track_d import (
        TrackDMainLineTemplates,
    )

    line = TrackDMainLineTemplates.flight_rescheduled(day_month="20 мая")
    assert "✈️" in line
    assert "<b>Улёт</b>" in line


def test_flight_not_flown_ru(ru_lang: None) -> None:
    _ = ru_lang
    from potential.features.potential_pipeline.templates.track_d import (
        TrackDMainLineTemplates,
    )

    line = TrackDMainLineTemplates.flight_not_flown(
        day_month="15 мая",
        short="проблемы",
    )
    assert "❌" in line
    assert "<b>Улёт</b>" in line
    assert "«проблемы»" in line


def test_sub_dif_templates_bilingual() -> None:
    from potential.features.potential_pipeline.templates.track_d import (
        SubDifTemplates,
    )

    for method_name in ("btn_injected", "btn_skipped", "btn_reschedule", "btn_back"):
        for lang in ("ru", "uz"):
            token = _lang_var.set(lang)
            try:
                result = getattr(SubDifTemplates, method_name)()
                assert result, f"{method_name}() returned empty for lang={lang}"
            finally:
                _lang_var.reset(token)


def test_sub_final_new_templates_bilingual() -> None:
    from potential.features.potential_pipeline.templates.track_d import (
        SubFinalNewTemplates,
    )

    for method_name in ("btn_flown", "btn_not_flown", "btn_reschedule", "btn_back"):
        for lang in ("ru", "uz"):
            token = _lang_var.set(lang)
            try:
                result = getattr(SubFinalNewTemplates, method_name)()
                assert result, f"{method_name}() returned empty for lang={lang}"
            finally:
                _lang_var.reset(token)


def test_main_card_btn_dif_bilingual() -> None:
    from potential.features.potential_pipeline.templates.main_card import (
        MainCardTemplates,
    )

    for lang in ("ru", "uz"):
        token = _lang_var.set(lang)
        try:
            assert MainCardTemplates.btn_dif(), f"btn_dif empty for lang={lang}"
        finally:
            _lang_var.reset(token)


def test_main_card_popup_coke_day_not_reached_bilingual() -> None:
    from potential.features.potential_pipeline.templates.main_card import (
        MainCardTemplates,
    )

    for lang in ("ru", "uz"):
        token = _lang_var.set(lang)
        try:
            result = MainCardTemplates.popup_coke_day_not_reached()
            assert result, f"popup empty for lang={lang}"
        finally:
            _lang_var.reset(token)
