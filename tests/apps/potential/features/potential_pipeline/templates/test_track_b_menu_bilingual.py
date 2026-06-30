"""S32: TrackBMenuTemplates bilingual assertions (templates.md rule 11)."""

from collections.abc import Generator

import pytest

from apps.potential.features.potential_pipeline.templates.track_b_menu import (
    TrackBMenuTemplates,
)
from libs.core.i18n import _lang_var


@pytest.fixture
def uz_lang() -> Generator[None]:
    token = _lang_var.set("uz")
    yield
    _lang_var.reset(token)


def test_btn_analyses_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert "Tahlillar" in TrackBMenuTemplates.btn_analyses()


def test_btn_doctor_1st_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert "1-shifokor" in TrackBMenuTemplates.btn_doctor_1st()


def test_btn_treatment_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert "Davolash" in TrackBMenuTemplates.btn_treatment()


def test_btn_doctor_2nd_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert "2-shifokor" in TrackBMenuTemplates.btn_doctor_2nd()


def test_btn_back_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert "Orqaga" in TrackBMenuTemplates.btn_back()
