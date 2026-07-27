"""T12 — the lab-question wording in both languages (templates.md §11).

Every manager-facing string has its UZ branch. The counter form mirrors the
doctor's (`question_to_doctor_days`) so the two lines read as one family.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ReceiveTemplates,
)
from libs.core.i18n import _lang_var


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_the_bare_line_reads_in_russian() -> None:
    assert ReceiveTemplates.question_to_lab() == "вопрос лаборатории"


def test_the_bare_line_reads_in_uzbek(uz_lang: None) -> None:
    assert ReceiveTemplates.question_to_lab() == "laboratoriyaga savol"


def test_the_counter_reads_in_russian() -> None:
    assert ReceiveTemplates.question_to_lab_days(3) == "вопрос лаборатории 3 дн."


def test_the_counter_reads_in_uzbek(uz_lang: None) -> None:
    assert ReceiveTemplates.question_to_lab_days(3) == "laboratoriyaga savol 3 kun"


def test_the_lab_and_doctor_lines_are_distinct() -> None:
    """A copy-paste that left «вопрос врачу» on the lab line would make the two
    performers indistinguishable in the list — the one thing the icon and the
    wording exist to prevent."""
    assert ReceiveTemplates.question_to_lab() != ReceiveTemplates.question_to_doctor()
    assert ReceiveTemplates.question_to_lab_days(3) != (
        ReceiveTemplates.question_to_doctor_days(3)
    )
