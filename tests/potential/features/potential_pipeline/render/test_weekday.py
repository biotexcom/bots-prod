"""Phase S11 — weekday_short + header_date_phrase bilingual."""

from __future__ import annotations

from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.weekday import (
    header_date_phrase,
    weekday_short,
)


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


@pytest.mark.parametrize(
    ("d", "expected"),
    [
        (date(2026, 4, 27), "пн"),
        (date(2026, 4, 28), "вт"),
        (date(2026, 5, 3), "вс"),
    ],
)
def test_weekday_short_ru(d: date, expected: str) -> None:
    assert weekday_short(d) == expected


def test_weekday_short_uz() -> None:
    _lang_var.set("uz")
    assert weekday_short(date(2026, 4, 27)) == "dush"


def test_header_date_phrase_ru() -> None:
    assert header_date_phrase(date(2026, 4, 27)) == "🗓 пн, 27 апреля"


def test_header_date_phrase_uz() -> None:
    _lang_var.set("uz")
    assert header_date_phrase(date(2026, 4, 27)) == "🗓 dush, 27 aprel"
