"""Phase S15c2 — bilingual assertions for donor verdict handler templates."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    DonorVerdictOkTemplates,
    DonorVerdictRejectedTemplates,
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


def test_donor_ok_picker_title_bilingual(ru_lang: None, uz_lang: None) -> None:
    _ = ru_lang
    _lang_var.set("ru")
    ru = DonorVerdictOkTemplates.picker_title()
    _lang_var.set("uz")
    uz = DonorVerdictOkTemplates.picker_title()
    assert ru != uz
    assert ru


def test_donor_ok_cancel_label_bilingual(ru_lang: None, uz_lang: None) -> None:
    _ = ru_lang
    _lang_var.set("ru")
    ru = DonorVerdictOkTemplates.btn_cancel()
    _lang_var.set("uz")
    uz = DonorVerdictOkTemplates.btn_cancel()
    assert "◀" in ru
    assert "◀" in uz
    assert ru != uz


def test_donor_rejected_cancel_label_bilingual(
    ru_lang: None,
    uz_lang: None,
) -> None:
    _ = ru_lang
    _lang_var.set("ru")
    ru = DonorVerdictRejectedTemplates.btn_cancel()
    _lang_var.set("uz")
    uz = DonorVerdictRejectedTemplates.btn_cancel()
    assert "◀" in ru
    assert "◀" in uz
    assert ru != uz
