"""F2-42: a source label WITH its colon is BOLD, the text after it regular.

Everywhere the «label: text» shape reaches an ACCORDION — both languages. The
`**` survives because accordion bodies are converted by `md_to_telegram_html` at
the embedding boundary (templates.md §13); the shipped `**Отклонения:**` in
`track_b_analyses_line` is the precedent.

Scope note: only strings that actually land in an accordion are bolded. A TOAST
(«⚠️ Врач отказал: …») is plain text with no converter behind it, so bolding it
would show the manager literal asterisks.
"""

from __future__ import annotations

from collections.abc import Generator

import pytest

from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ReceiveTemplates,
)
from apps.potential.features.potential_pipeline.templates.period_templates import (
    CokeStopTemplates,
)
from libs.core.i18n import _lang_var


@pytest.fixture
def uz() -> Generator[None]:
    token = _lang_var.set("uz")
    yield
    _lang_var.reset(token)


def test_lab_no_show_fact_bolds_its_label() -> None:
    assert ReceiveTemplates.lab_no_show_fact().startswith("**Лаборатория:**")


def test_lab_no_show_fact_bolds_its_label_uz(uz: None) -> None:
    _ = uz
    assert ReceiveTemplates.lab_no_show_fact().startswith("**Laboratoriya:**")


def test_coke_auto_stop_reason_bolds_its_label() -> None:
    assert CokeStopTemplates.auto_stop_reason("dif_injected").startswith(
        "**Причина закрытия:**"
    )


def test_coke_auto_stop_reason_bolds_its_label_uz(uz: None) -> None:
    _ = uz
    assert CokeStopTemplates.auto_stop_reason("dif_injected").startswith(
        "**Yopilish sababi:**"
    )


def test_the_words_after_the_label_stay_regular() -> None:
    """Only the label+colon is bold — the manager's/lab's words are not shouted."""
    text = ReceiveTemplates.lab_no_show_fact()
    assert text.count("**") == 2  # exactly one bold span, at the front
    assert text.endswith("девушка не пришла")
