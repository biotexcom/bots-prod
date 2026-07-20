"""f9 §4.7 — the two owner-approved pre-entry popups, both languages.

Every trainee-facing string has its UZ branch (templates.md §11); these two
were approved verbatim by the owner on 2026-07-20.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
    popup_for_cause,
)
from libs.core.i18n import _lang_var


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_dif_surrogate_pre_entry_popup_ru() -> None:
    assert (
        MainCardTemplates.popup_dif_surrogate_pre_entry()
        == "🔴 Врач отказал в программе сурмама — ДИФ закрыт"
    )


def test_dif_surrogate_pre_entry_popup_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert (
        MainCardTemplates.popup_dif_surrogate_pre_entry()
        == "🔴 Shifokor surmama dasturini rad etdi — DIF yopiq"
    )


def test_pre_entry_stop_popup_ru() -> None:
    assert (
        MainCardTemplates.popup_pre_entry_stop()
        == "🔴 Врач отказал до анализов — девушку можно только в архив"
    )


def test_pre_entry_stop_popup_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert (
        MainCardTemplates.popup_pre_entry_stop()
        == "🔴 Shifokor tahlillargacha rad etdi — qizni faqat arxivga"
    )


def test_the_pre_entry_stop_wears_its_own_wording_on_both_gates() -> None:
    # The shipped reject-stop keeps «Врач отказал»; the pre-entry stop says
    # «до анализов» — the manager must be able to tell them apart.
    for gate in ("dif", "flight"):
        assert popup_for_cause("pre_entry_stop", gate=gate) == (  # type: ignore[arg-type]
            "🔴 Врач отказал до анализов — девушку можно только в архив"
        )
        assert popup_for_cause("rejected_stop", gate=gate) == (  # type: ignore[arg-type]
            "🔴 Врач отказал — девушку можно только в архив"
        )
