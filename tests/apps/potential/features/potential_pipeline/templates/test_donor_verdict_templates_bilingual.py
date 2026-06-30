"""SubDonorVerdictTemplates bilingual assertions."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    SubDonorVerdictTemplates,
)
from libs.core.i18n import _lang_var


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


def test_sub_donor_verdict_body_ru(ru_lang: None) -> None:
    _ = ru_lang
    out = SubDonorVerdictTemplates.body(day_month="22 мая")
    assert "🥼🥼" in out
    assert "<b>2-й врач</b>" in out
    assert "22 мая" in out


def test_sub_donor_verdict_body_uz(uz_lang: None) -> None:
    _ = uz_lang
    out = SubDonorVerdictTemplates.body(day_month="22 may")
    assert "🥼🥼" in out
    assert "<b>2-shifokor</b>" in out
    assert "22 may" in out


def test_btn_donor_ok_bilingual(uz_lang: None) -> None:
    _ = uz_lang
    out = SubDonorVerdictTemplates.btn_donor_ok()
    assert "🟢" in out
    assert "Mos keladi" in out


def test_btn_donor_rejected_bilingual_ru(ru_lang: None) -> None:
    _ = ru_lang
    out = SubDonorVerdictTemplates.btn_donor_rejected()
    assert "❌" in out
    assert "Не подходит" in out


def test_btn_back_uz(uz_lang: None) -> None:
    _ = uz_lang
    out = SubDonorVerdictTemplates.btn_back()
    assert out == "◀ Orqaga"
