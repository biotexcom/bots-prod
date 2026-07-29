"""ThreadTemplates — the thread's two buttons, both languages."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from apps.potential.features.potential_pipeline.templates.thread_templates import (
    ThreadTemplates,
)
from libs.core.i18n import _lang_var


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_ru_branch() -> None:
    _lang_var.set("ru")
    assert ThreadTemplates.reply_label() == "Ответить"
    assert ThreadTemplates.read_label() == "Прочитано"
    assert ThreadTemplates.read_toast() == "Прочитано"


def test_uz_branch(uz_lang: None) -> None:
    _ = uz_lang
    assert ThreadTemplates.reply_label() == "Javob berish"
    assert ThreadTemplates.read_label() == "O'qildi"
    assert ThreadTemplates.read_toast() == "O'qildi"
