"""Phase S15c1 — bilingual assertions for donor-verdict templates.

Covers `AnalysisMainLineTemplates.track_b_doctor_2nd_*` (Y-format track-line
strings per S14 §7.7 Rule 10) and `SubDonorVerdictTemplates` (sub-card body +
button labels). RU/UZ both branches per `.claude/rules/templates.md §11`.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.analysis_templates import (
    AnalysisMainLineTemplates,
    SubDonorVerdictTemplates,
)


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


# -- track_b_doctor_2nd_waiting -------------------------------------------


def test_doctor_2nd_waiting_ru(ru_lang: None) -> None:
    _ = ru_lang
    out = AnalysisMainLineTemplates.track_b_doctor_2nd_waiting(day_month="22 мая")
    assert out == "🥼🥼 <b>2-й врач</b> 22 мая"


def test_doctor_2nd_waiting_uz(uz_lang: None) -> None:
    _ = uz_lang
    out = AnalysisMainLineTemplates.track_b_doctor_2nd_waiting(day_month="22 may")
    assert "🥼🥼" in out
    assert "<b>2-shifokor</b>" in out
    assert "22 may" in out


# -- track_b_closed_doctor_2nd_ok -----------------------------------------


def test_closed_doctor_2nd_ok_ru(ru_lang: None) -> None:
    _ = ru_lang
    out = AnalysisMainLineTemplates.track_b_closed_doctor_2nd_ok(day_month="22 мая")
    assert out == "✅ <b>2-й врач</b> 22 мая"


def test_closed_doctor_2nd_ok_uz(uz_lang: None) -> None:
    _ = uz_lang
    out = AnalysisMainLineTemplates.track_b_closed_doctor_2nd_ok(day_month="22 may")
    assert "✅" in out
    assert "<b>2-shifokor</b>" in out


# -- track_b_closed_doctor_2nd_rejected -----------------------------------


def test_closed_doctor_2nd_rejected_ru(ru_lang: None) -> None:
    _ = ru_lang
    out = AnalysisMainLineTemplates.track_b_closed_doctor_2nd_rejected(
        day_month="22 мая",
        short="Низкий АМГ",
    )
    assert out == "❌ <b>2-й врач</b> 22 мая\n«Низкий АМГ»"


def test_closed_doctor_2nd_rejected_uz(uz_lang: None) -> None:
    _ = uz_lang
    out = AnalysisMainLineTemplates.track_b_closed_doctor_2nd_rejected(
        day_month="22 may",
        short="Past AMG",
    )
    assert "❌" in out
    assert "<b>2-shifokor</b>" in out
    assert "«Past AMG»" in out


# -- SubDonorVerdictTemplates ---------------------------------------------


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
    assert "✅" in out
    assert "Mos" in out


def test_btn_donor_rejected_bilingual_ru(ru_lang: None) -> None:
    _ = ru_lang
    out = SubDonorVerdictTemplates.btn_donor_rejected()
    assert "❌" in out
    assert "Не подходит" in out


def test_btn_back_uz(uz_lang: None) -> None:
    _ = uz_lang
    out = SubDonorVerdictTemplates.btn_back()
    assert out == "◀ Orqaga"
